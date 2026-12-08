# Knowledge service (RAG)

Cited answers from GridSense SOPs, guides, and standards, or an explicit refusal.

## Run
```powershell
copy .env.example .env         # set LLM_PROVIDER=groq, LLM_API_KEY, LLM_MODEL=openai/gpt-oss-120b, JWT_SECRET
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
.\.venv\Scripts\python.exe -m pytest -q   # 59 offline tests (uses FakeLLM, no API calls)
```

## React JS UI (`ui/`)
- **Served by FastAPI** (after `npm run build` in `ui/` or inside Docker): open `http://localhost:8000/`
- **Dev server (hot reload)**:
  ```powershell
  cd ui; npm install; npm run dev
  ```
  Open `http://localhost:5173` (proxies `/api`, `/health`, `/ready`, `/model-info`, `/metrics` to `127.0.0.1:8000`).
- Mint a dev JWT for the UI: `.\.venv\Scripts\python.exe scripts\09_make_token.py engineer` (or `admin` for uploads).

## Endpoints (`/api/v1` unless noted)
- `POST /api/v1/ask` (`engineer`, `operator`) — verified answer with citations and provenance (`index_version`, `llm`, `zone`)
- `GET /api/v1/ask/stream` (`engineer`, `operator`) — SSE `stage` events, one verified `answer`, then `done`
- `GET /api/v1/documents` (`engineer`, `admin`) — indexed document versions and status (`current` / `superseded`)
- `POST /api/v1/documents` (`admin`) — PDF upload, idempotent by `(doc_id, version)`, newer version supersedes older
- `GET /health` (public), `GET /ready` (public, 503 if not loaded), `GET /model-info` & `GET /index-info` (authenticated), `GET /metrics` (public Prometheus text)

## Pipeline
`parse -> clause chunks + metadata -> dense (bge-small) + BM25 -> RRF (k=60) -> LLM query rewrite -> cross-encoder rerank (ms-marco-MiniLM-L-6-v2, max of orig & rewrite) -> zones (>=0 answer, <-9 refuse, else check) -> LLM judge -> generate with [n] citations -> normalize & verify -> LLM faithfulness check (1 repair) -> answer or refusal`

Every failure path fails closed (`"I cannot find this in the provided documents."`).

## Evaluation
`python scripts/22_eval_all.py` runs 73 questions (`dev`: 32, `held-out 1`: 14, `held-out 2`: 13, `held-out 3 (CLEAN)`: 14) with `CachedLLM` and `Strict` error checking:
- **Clean set (`held-out 3`, 14 q)**: `4/8` answerable answered (`3/4` cites gold, `2/4` cites all gold), `6/6` unanswerable refused (`1.00`), behaviour accuracy `0.714`, `Hit@3 = 0.62`, `Hit@5 = 0.75`, `MRR@3 = 0.50`.
- **Development / seen sets (59 q)**: `40/40` answerable answered, `19/19` unanswerable refused (`1.000` behaviour accuracy; optimistic because thresholds/rewrite prompts were tuned on them).

## Docs
- [docs/decisions/001-retrieval-design.md](docs/decisions/001-retrieval-design.md)
- [docs/decisions/002-llm-provider.md](docs/decisions/002-llm-provider.md)
- [docs/decisions/003-limits-and-tradeoffs.md](docs/decisions/003-limits-and-tradeoffs.md)
- [docs/index-card-and-runbook.md](docs/index-card-and-runbook.md)
- [AGENTS.md](AGENTS.md)
