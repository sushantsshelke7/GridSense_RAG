import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import time
from app.core import metrics
from app.api import health
from app.api.v1 import router as v1_router
from app.core.errors import register_error_handlers
from app.generation.faithfulness import make_checker
from app.generation.judge import make_judge
from app.generation.llm import FakeLLM, make_llm
from app.ingestion.parse import parse_all
from app.ingestion.service import build_catalog, index_version, write_chunks_atomic
from app.retrieval.dense import load_chunks
from app.retrieval.pipeline import KnowledgeRetriever
from app.retrieval.rewrite import make_rewriter


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load everything once at startup, not per request. A failure here stops the service early.
    chunks_path = Path(os.getenv("KNOWLEDGE_CHUNKS_PATH", "data/chunks.jsonl"))
    docs_dir = Path(os.getenv("KNOWLEDGE_DOCS_DIR", "data/documents"))
    if not chunks_path.exists():
        write_chunks_atomic(chunks_path, parse_all(docs_dir))
    chunks = load_chunks(chunks_path)
    llm = make_llm()
    app.state.llm = llm
    app.state.judge = make_judge(llm)
    # With the fake LLM (tests) there is no real model to audit with, so the check is skipped.
    app.state.checker = None if isinstance(llm, FakeLLM) else make_checker(llm)
    app.state.retriever = KnowledgeRetriever(str(chunks_path), rewriter=make_rewriter(llm))
    app.state.chunks_path, app.state.docs_dir = chunks_path, docs_dir
    app.state.documents = build_catalog(chunks)
    app.state.index_version = index_version(chunks_path)
    yield
    app.state.retriever = None


def create_app() -> FastAPI:
    app = FastAPI(title="Knowledge Service", version="0.2.0", lifespan=lifespan)
    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(v1_router, prefix="/api/v1")

    ui_dist = Path("ui/dist")
    if (ui_dist / "index.html").is_file():
        assets_dir = ui_dist / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="ui-assets")

        @app.get("/", include_in_schema=False)
        def ui_index():
            return FileResponse(ui_dist / "index.html")

    @app.middleware("http")
    async def metrics_middleware(request: Request, call_next):
        t = time.perf_counter()
        response = await call_next(request)
        metrics.record(request.url.path, response.status_code, time.perf_counter() - t)
        return response
    return app


app = create_app()