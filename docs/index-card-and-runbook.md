# Index card and runbook

## Index card
- Purpose: answer engineer questions from 9 synthetic PDFs, with citations.
- Data: 73 clause chunks (8 current documents, SOP-02 v1.0 superseded). Version and status per chunk.
- Models: BAAI/bge-small-en-v1.5, ms-marco-MiniLM-L-6-v2, Groq openai/gpt-oss-120b (setting).
- Limits: parser expects numbered-clause PDFs; thresholds (0 / -9) tuned on dev questions;
  small test sets; answers can omit a second relevant clause.
- Re-index rule: any POST /documents rebuilds the index; index_version changes.

## Runbook
- Unhealthy? GET /health (alive), /ready (index loaded, 503 if not), /metrics (status codes, latency).
- Many refusals: check /model-info llm and the Groq quota (tokens per day). Refusals on LLM errors are by design.
- 500 "authentication is not configured": JWT_SECRET missing.
- Bad upload (422): file must be a PDF in numbered-clause format.
- Rollback index: restore data/chunks.jsonl from git and restart.
