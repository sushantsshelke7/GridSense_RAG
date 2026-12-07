# Knowledge service (RAG)

Cited answers from GridSense SOPs, guides and standards, or an explicit refusal.

## Run
    $env:JWT_SECRET = "<32+ chars>"
    uvicorn app.main:app          # copy .env.example to .env and set LLM_API_KEY, LLM_PROVIDER, LLM_MODEL
    pytest -q                     # tests use a fake LLM, no API calls

## Endpoints (/api/v1 unless noted)
- POST /ask, GET /ask/stream (SSE: stage events, one verified answer, done) - roles engineer, operator
- GET /documents (engineer, admin), POST /documents (admin; PDF upload, idempotent by doc_id+version)
- /health, /ready, /model-info, /index-info (authenticated), /metrics (public: counts and version only)

## Pipeline
parse -> clause chunks + metadata -> dense (bge-small) + BM25 -> RRF -> LLM query rewrite
-> cross-encoder rerank (best of original and rewrite) -> zones (answer / check / refuse)
-> judge (check zone) -> generate with citations -> citation verify -> faithfulness check
(one repair attempt) -> answer or refusal. Every failure path refuses (fail closed).

## Evaluation
`python scripts/22_eval_all.py` (dev, held-out 1-3). Only held-out 3 is clean. Small sets
(about 14 questions each): indications, not measurements. Data is synthetic.

## Docs
docs/decisions/ (001 retrieval and refusal, 002 LLM provider, 003 limits), docs/index-card-and-runbook.md
