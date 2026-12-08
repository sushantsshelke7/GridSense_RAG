# 002: LLM provider

Status: DECIDED 2026-12-08

## Context
The service needs an LLM for query rewriting, check-zone judging, grounded cited
answers, and faithfulness auditing. The documents are fictional training PDFs, so a
free hosted tier is acceptable, and latency matters on multi-step verification.

## Options considered
1. Google Gemini free tier (`gemini-3.6-flash`, `gemini-3.5-flash`)
2. Groq free tier (`openai/gpt-oss-120b`)
3. Local model (rejected: limited CPU/RAM on the development laptop alongside
   `BAAI/bge-small-en-v1.5` and `ms-marco-MiniLM-L-6-v2`)

## What we measured
- Gemini `gemini-3.6-flash`: one-word reply took 48.8 s.
- Gemini `gemini-3.5-flash`: HTTP 504 `DEADLINE_EXCEEDED` after 59 s.
- Gemini `gemini-2.5-flash`: 404, unavailable to new keys.
- Groq `openai/gpt-oss-120b`: sub-second single replies; full 73-question evaluation
  (with disk cache enabled) completed in 412 s (`134` new calls, `113` cached) with
  0 errors.

## Decision
Use Groq with `openai/gpt-oss-120b` (`LLM_REASONING_EFFORT=low`, `temperature=0`,
`max_tokens=2048`) behind a swappable `LLM` protocol (`FakeLLM`, `GroqLLM`,
`GeminiLLM`) configured via `.env` (`LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`,
`LLM_REASONING_EFFORT`).

## Consequences
- **Rate limits & fail-fast**: `GroqLLM` retries transient 429/5xx/timeouts with
  backoff, honours `retry-after`, and fails fast on daily-quota (`TPD` / `retry-after > 60s`)
  errors so quota exhaustion never masquerades as a valid refusal in evaluation.
- **Evaluation caching**: `CachedLLM` (`data/cache/llm_cache.jsonl`) is used in
  evaluation scripts only (keyed by model, reasoning effort, system prompt, and user
  prompt) to conserve the 200k tokens/day Groq free-tier budget.
- **Citation normalization**: model variants emit fullwidth brackets (`【1】`), grouped
  citations (`[1, 2]`), or narrow spaces (`\u202f`); `normalize_citations` standardizes
  them before deterministic verification (`tests/test_verify.py`).
- **Offline tests**: `LLM_API_KEY=""` in tests selects `FakeLLM`, keeping all 58
  pytest cases offline and deterministic.
- **Secrets**: `.env` is git-ignored; `.env.example` holds variable names only.
