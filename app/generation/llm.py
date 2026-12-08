"""LLM interface: a fake for tests, Groq and Gemini implementations, and a disk cache for evaluation."""
import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Protocol

from dotenv import load_dotenv

load_dotenv()   # reads .env into environment variables (the file is git-ignored)

REFUSAL = "I cannot find this in the provided documents."


class LLM(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class FakeLLM:
    """Test double: returns the first passage verbatim with a citation. No intelligence."""

    def complete(self, system: str, user: str) -> str:
        m = re.search(r"\[1\] [^\n]*\n([^\n]+)", user)
        return f"{m.group(1)} [1]" if m else REFUSAL


class GroqLLM:
    """Groq's OpenAI-compatible chat endpoint, called directly over HTTPS."""
    URL = "https://api.groq.com/openai/v1/chat/completions"
    RETRY_CODES = {429, 500, 502, 503, 504}

    def __init__(self, model: str | None = None, api_key: str | None = None,
                 temperature: float = 0.0, max_retries: int = 4, timeout: float = 30.0):
        import requests
        self._requests = requests
        self._key = api_key or os.getenv("LLM_API_KEY")
        if not self._key:
            raise RuntimeError("LLM_API_KEY is not set (put it in .env)")
        self.model = model or os.getenv("LLM_MODEL") or "llama-3.3-70b-versatile"
        self.temperature, self.max_retries, self.timeout = temperature, max_retries, timeout

    def complete(self, system: str, user: str) -> str:
        requests = self._requests
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "temperature": self.temperature,
            "max_tokens": 2048,   # reasoning models spend part of this on thinking
        }
        effort = os.getenv("LLM_REASONING_EFFORT")
        if effort:
            payload["reasoning_effort"] = effort   # low / medium / high for gpt-oss models
        headers = {"Authorization": f"Bearer {self._key}"}
        for attempt in range(self.max_retries):
            last = attempt == self.max_retries - 1
            try:
                r = requests.post(self.URL, json=payload, headers=headers, timeout=self.timeout)
            except (requests.Timeout, requests.ConnectionError):
                if last:
                    raise
                time.sleep(2 ** (attempt + 1))
                continue
            if r.status_code in self.RETRY_CODES:
                try:
                    wait = float(r.headers.get("retry-after", ""))
                except ValueError:
                    wait = 2 ** (attempt + 1)
                body_lower = r.text.lower()
                if wait > 60 or "tokens per day" in body_lower or "tpd" in body_lower:
                    raise RuntimeError(f"Groq daily/long rate limit, retry in about {wait:.0f}s: {r.text[:250]}")
                if not last:
                    time.sleep(min(wait, 30))
                    continue
            if not r.ok:
                raise RuntimeError(f"Groq HTTP {r.status_code}: {r.text[:300]}")
            # An empty reply becomes "" -> verifier sees no citation -> refusal.
            return (r.json()["choices"][0]["message"]["content"] or "").strip()


class GeminiLLM:
    RETRY_CODES = {429, 500, 503, 504}

    def __init__(self, model: str | None = None, api_key: str | None = None,
                 temperature: float = 0.0, max_retries: int = 4):
        from google import genai
        from google.genai import errors, types

        key = api_key or os.getenv("LLM_API_KEY")
        if not key:
            raise RuntimeError("LLM_API_KEY is not set (put it in .env)")
        self._types, self._errors = types, errors
        self.client = genai.Client(
            api_key=key,
            http_options=types.HttpOptions(timeout=60_000),   # milliseconds
        )
        self.model = model or os.getenv("LLM_MODEL") or "gemini-3.6-flash"
        self.temperature = temperature
        self.max_retries = max_retries

    def complete(self, system: str, user: str) -> str:
        config = self._types.GenerateContentConfig(
            system_instruction=system, temperature=self.temperature, max_output_tokens=2048)
        for attempt in range(self.max_retries):
            try:
                resp = self.client.models.generate_content(
                    model=self.model, contents=user, config=config)
                return (resp.text or "").strip()
            except self._errors.APIError as e:
                if e.code not in self.RETRY_CODES or attempt == self.max_retries - 1:
                    raise
                time.sleep(2 ** (attempt + 1))


class CachedLLM:
    """Wraps any LLM and remembers replies on disk. For EVALUATION scripts only.
    Same model + same prompt -> same reply, so reruns are free, resumable and reproducible.
    Delete data/cache/ to measure run-to-run variation or after changing the model."""

    def __init__(self, inner, path="data/cache/llm_cache.jsonl"):
        self.inner = inner
        self.model = getattr(inner, "model", type(inner).__name__)
        self.path = Path(path)
        self.hits = self.misses = 0
        self._cache: dict = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self._cache[rec["key"]] = rec["reply"]

    def complete(self, system: str, user: str) -> str:
        effort = os.getenv("LLM_REASONING_EFFORT", "")
        key = hashlib.sha256("\x00".join([str(self.model), effort, system, user]).encode("utf-8")).hexdigest()
        if key in self._cache:
            self.hits += 1
            return self._cache[key]
        reply = self.inner.complete(system, user)
        self.misses += 1
        if reply:   # never remember an empty reply
            self._cache[key] = reply
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"key": key, "reply": reply}, ensure_ascii=False) + "\n")
        return reply


def make_llm() -> LLM:
    """The configured provider if a key is set, otherwise the fake (tests and CI)."""
    if not os.getenv("LLM_API_KEY"):
        return FakeLLM()
    provider = os.getenv("LLM_PROVIDER", "gemini").lower()
    if provider == "groq":
        return GroqLLM()
    if provider == "gemini":
        return GeminiLLM()
    raise RuntimeError(f"Unknown LLM_PROVIDER: {provider!r} (use 'groq' or 'gemini')")