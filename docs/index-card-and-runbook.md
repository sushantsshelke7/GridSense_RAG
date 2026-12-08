# Index card and runbook

## Index card
- **Purpose**: Answer power-utility engineer questions from 9 synthetic GridSense PDFs with clause-level citations, or fail closed.
- **Corpus**: 73 clause chunks across 9 PDFs (`GUIDE-01`, `SOP-01`, `SOP-02 v1.0` superseded, `SOP-02 v2.0` current, `SOP-03`–`SOP-06`, `STD-01`). Version and status stored per chunk; `status="current"` filtered by default.
- **Models**: `BAAI/bge-small-en-v1.5` (dense), `cross-encoder/ms-marco-MiniLM-L-6-v2` (reranker), Groq `openai/gpt-oss-120b` (`LLM_REASONING_EFFORT=low`, configurable via `.env`).
- **Thresholds & verification**: Rerank score `>= 0.0` answers, `< -9.0` refuses, in between invokes LLM judge (`YES`/`NO`); deterministic citation check + LLM faithfulness check with 1 repair attempt.
- **Limits**: Parser expects numbered-clause PDFs; thresholds (`0` / `-9`) tuned on dev; small synthetic eval sets (`held-out 3` clean accuracy `0.714`, refusal `1.00`); answers may cite one of two relevant clauses.
- **Re-index rule**: `POST /api/v1/documents` validates, parses, rebuilds the hybrid index off-line, atomically updates `data/chunks.jsonl`, and swaps the live retriever; `index_version` (`chunks-<sha256[:8]>`) updates automatically.

## Runbook
- **Service health**: `GET /health` (liveness), `GET /ready` (503 until lifespan finishes loading models/index), `GET /metrics` (Prometheus request counters, latency sum, `knowledge_info`), `GET /model-info` or `/index-info` (authenticated metadata).
- **High refusal rate**: Inspect `/model-info` (`llm`, `index_version`) and check Groq API quota (200k tokens/day free tier) or logs. LLM/judge/checker failures intentionally fail closed as refusals.
- **HTTP 500 `authentication is not configured`**: `JWT_SECRET` env var is missing or empty.
- **HTTP 422 on upload**: Upload must be a `.pdf` (`<= 5 MB`) matching the GridSense numbered-clause format.
- **Rollback index**: Restore `data/chunks.jsonl` and `data/documents/` from git and restart the service.
