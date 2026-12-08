# AGENTS.md — GridSense Knowledge (RAG) Service

Context and operational guardrails for engineers and coding agents working in `services/knowledge`.

## Scope & Layout
- `app/main.py`: FastAPI app, `lifespan` (loads chunks, models, retriever, judge, checker once), request/metrics middleware.
- `app/api/health.py`: `/health`, `/ready`, `/model-info`, `/index-info` (Pydantic `response_model`s), `/metrics` (Prometheus plain text).
- `app/api/v1/{ask.py,documents.py}`: `/api/v1/ask`, `/api/v1/ask/stream` (SSE), `/api/v1/documents` (GET/POST).
- `app/schemas/`: Pydantic request/response schemas (`ask.py`, `documents.py`, `health.py`).
- `app/core/`: `security.py` (Bearer JWT HS256 via `JWT_SECRET`, roles `operator`/`engineer`/`admin`), `errors.py` (`{code, message, request_id}` envelope + `X-Request-ID` middleware), `metrics.py`.
- `app/ingestion/`: `parse.py` (PyMuPDF clause parser + `GUIDE-01` row-by-row table rebuild -> 73 chunks), `service.py` (atomic idempotent PDF upload by `(doc_id, version)` + supersession).
- `app/retrieval/`: `dense.py` (`BAAI/bge-small-en-v1.5` + `faiss.IndexFlatIP`), `sparse.py` (`BM25Okapi` preserving `sop-03`), `hybrid.py` (RRF `k=60`), `rewrite.py`, `rerank.py` (`cross-encoder/ms-marco-MiniLM-L-6-v2`), `pipeline.py`.
- `app/generation/`: `prompt.py`, `llm.py` (`FakeLLM`, `GroqLLM`, `GeminiLLM`, `CachedLLM`), `judge.py`, `verify.py`, `faithfulness.py`, `answer.py`.
- `data/documents/`: 9 synthetic PDFs (the only corpus). `data/chunks.jsonl`: 73 parsed chunks.
- `data/eval/`: `retrieval_questions.json` + `unanswerable_questions.json` (dev: 24+8), `heldout_questions.json` (seen: 8+6), `heldout2_questions.json` (seen: 8+5), `heldout3_questions.json` (clean: 8+6), and run outputs (`all_run.json`, etc.).
- `docs/decisions/`: `001-retrieval-design.md`, `002-llm-provider.md`, `003-limits-and-tradeoffs.md`, plus `docs/index-card-and-runbook.md`.
- `tests/`: Offline pytest suite (59 tests using `FakeLLM` / stubs; `LLM_API_KEY=""`).

## Validated Design Invariants (Do Not Break)
1. **Ingestion**: Stripping headers/footers, parsing `Document X | Version | Effective | Status`, 1 chunk per numbered clause, `GUIDE-01` table rebuilt as 4 row chunks (`3.T1`–`3.T4`), `embed_text` prefix `"{doc_id} v{version} ({title}) | Section {n}: {title}\n{clause} {text}"`. Expect **73 chunks**.
2. **Versioning**: `SOP-02 v1.0` (6 chunks) is indexed as `status="superseded"` and filtered out by default (`status="current"`). `SOP-02 v2.0` is current. Uploading a newer version via `POST /api/v1/documents` marks older current versions `superseded` and swaps `retriever.hybrid` atomically after persistence.
3. **Retrieval**: Hybrid (`bge-small` cosine + `BM25` with `[a-z0-9]+(?:-[a-z0-9]+)*`) -> RRF (`k=60`) -> LLM query rewrite -> RRF fuse (`pool=10`) -> cross-encoder scores both original and rewritten query and keeps `max` per chunk -> top `k=5` passed to generator.
4. **Refusal & Fail-Closed**:
   - Top rerank score `>= 0.0` -> `answer`; `< -9.0` -> `refuse`; `-9.0 <= score < 0.0` -> `check` (LLM judge `YES`/`NO`).
   - Any judge error, unclear reply, missing/invalid citation, or faithfulness failure after 1 repair attempt fails closed with exact refusal string `"I cannot find this in the provided documents."`.
5. **Prompt & Verification**:
   - Passages wrapped in `<passages>...</passages>` and questions in `<question>...</question>`; `<passages>`/`<question>` tags stripped case-insensitively.
   - `normalize_citations` converts `【1】`, `[1, 2]`, and `\u202f`/`\u00a0` before `verify()`.
   - Live prompt-injection probe script: `scripts/23_redteam_injection.py` (`3/3` pass against `GroqLLM`).
6. **API & Team Contracts (`contracts/api/knowledge.yaml`)**:
   - Use plain `def` (not `async def`) on blocking endpoints (`/ask`, `/ask/stream`, `/documents`).
   - Roles: `/ask` and `/ask/stream` allow `engineer`, `operator` (reject `admin` with 403); `GET /documents` allows `engineer`, `admin` and returns `{"items": [...]}`; `POST /documents` allows `admin` only and falls back to `KNOWLEDGE_UPLOAD_DIR` / `chunks_path.parent / "uploads"` when `KNOWLEDGE_DOCS_DIR` is mounted read-only.
   - `AskResponse` includes `reason`, and `Citation` includes `document`, `score`, `snippet` alongside `doc_id`, `version`, `clause`, `page`, `text`.
   - `/ask/stream` emits `stage` events, one verified `answer` event, then `done` (never unverified tokens).

## Environment & Tooling Notes (Windows 11 / PowerShell 5.1)
- Python 3.13 `.venv`, CPU only, limited RAM — load models once; avoid launching multiple heavy Python processes simultaneously.
- Use `;` instead of `&&` in PowerShell 5.1.
- Run tests: `.\.venv\Scripts\python.exe -m pytest -q` (must pass completely offline with `LLM_API_KEY=""`). Note: in restricted Windows sandboxes, `faiss` DLL loading or external Groq HTTPS calls may fail (`0xc0000008` / DNS failure) and require unsandboxed execution.
- Save `requirements.txt` as UTF-8 (no UTF-16 BOM from PowerShell `>`).

## LLM & Evaluation Rules
- Default configured provider: Groq `openai/gpt-oss-120b`, `temperature=0.0`, `LLM_REASONING_EFFORT=low`, `max_tokens=2048`.
- Groq free tier is 200k tokens/day per organization: `GroqLLM` fails fast on daily-quota (`TPD` / `retry-after > 60s`), and `scripts/22_eval_all.py` uses `CachedLLM` (`data/cache/llm_cache.jsonl`) plus `Strict` so LLM errors abort the run (`sys.exit(1)`) instead of being counted as refusals.
- **Clean eval integrity**: `held-out 3` is the clean evaluation set (`14` questions, `0.714` behaviour accuracy, `1.00` refusal accuracy). **Do not** tune prompts, thresholds, or questions based on `held-out 3` results unless creating a new, unseen held-out set for reporting.

## Git & Secrets Hygiene
- `.gitignore` must exclude `.env`, `.venv/`, `data/cache/`, `__pycache__/`, `.pytest_cache/`, `*.faiss`.
- Never commit API keys, `.env`, or `data/cache/`. Keep `.env.example` keys-only.
