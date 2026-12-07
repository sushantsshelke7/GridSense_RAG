# 002: LLM provider

Status: DECIDED 2026-12-07

## Context
The service needs an LLM for grounded, cited answers and for the check-zone
judge. Both run on every uncertain question, so latency matters. The documents
are fictional, so a free hosted tier is acceptable.

## Options considered
1. Google Gemini free tier (gemini-3.6-flash, gemini-3.5-flash)
2. Groq free tier (openai/gpt-oss-120b)
3. Local model (rejected: the development laptop ran out of memory loading
   the embedding and reranker models alone)

## What we measured
- Gemini gemini-3.6-flash: a one-word reply took 48.8 s.
- Gemini gemini-3.5-flash: HTTP 504 DEADLINE_EXCEEDED after 59 s.
- Gemini gemini-2.5-flash: 404, no longer available to new users.
- Groq openai/gpt-oss-120b: one-word reply in 0.7 s; a full retrieve, generate
  and verify run in about 1 s; the 32-question dev evaluation finished in
  about a minute.
- Groq's models list did not include llama-3.3-70b-versatile, so the model was
  chosen from the list the key could actually use.

## Decision
Groq with openai/gpt-oss-120b, behind a swappable LLM interface (FakeLLM,
GroqLLM, GeminiLLM). The provider and model are settings in .env
(LLM_PROVIDER, LLM_MODEL, LLM_REASONING_EFFORT), so changing them needs no
code change. Temperature is 0. Reasoning effort is low and max_tokens is 2048,
because reasoning tokens count against the output limit and a cut-off reply
would come back empty.

## Consequences
- Free-tier rate limits apply; calls retry on 429 and 5xx with backoff and
  honour the retry-after header.
- The model wrote citations with fullwidth brackets (【1】) and narrow spaces,
  which the verifier rejected. Fixed by normalising citation formats before
  verification (tests/test_verify.py). Strict about meaning, tolerant about
  formatting.
- Tests never call the real API: LLM_API_KEY is set to empty in the tests, so
  the fake LLM is used and the judge fails closed.
- Prompts leave the machine. This is fine for fictional documents, not for real
  customer data.
- The API key lives only in .env (git-ignored); .env.example lists names only.
  The git history was checked and contains no .env file.
- Model names change quickly on both providers, so the model is a setting.
- TODO: compare against openai/gpt-oss-20b and qwen/qwen3.8-27b on a fresh
  held-out set.