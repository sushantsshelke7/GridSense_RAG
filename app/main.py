import hashlib
from contextlib import asynccontextmanager
from pathlib import Path
from app.generation.judge import make_judge
from fastapi import FastAPI
from app.retrieval.rewrite import make_rewriter
from app.api import health
from app.api.v1 import router as v1_router
from app.core.errors import register_error_handlers
from app.generation.llm import make_llm
from app.retrieval.dense import load_chunks
from app.retrieval.pipeline import KnowledgeRetriever

CHUNKS_PATH = Path("data/chunks.jsonl")   # run from the knowledge folder; make configurable later


def build_catalog(chunks: list[dict]) -> list[dict]:
    docs: dict = {}
    for c in chunks:
        d = docs.setdefault((c["doc_id"], c["version"]), {
            "doc_id": c["doc_id"], "title": c["doc_title"], "version": c["version"],
            "status": c["status"], "effective_date": c["effective_date"],
            "source_file": c["source_file"], "chunks": 0})
        d["chunks"] += 1
    return sorted(docs.values(), key=lambda d: (d["doc_id"], d["version"]))


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load everything once at startup, not per request. A failure here stops the service early.
    chunks = load_chunks(CHUNKS_PATH)
    llm = make_llm()
    app.state.llm = llm
    app.state.retriever = KnowledgeRetriever(str(CHUNKS_PATH), rewriter=make_rewriter(llm))
    app.state.judge = make_judge(app.state.llm)
    app.state.documents = build_catalog(chunks)
    app.state.index_version = "chunks-" + hashlib.sha256(CHUNKS_PATH.read_bytes()).hexdigest()[:8]
    yield
    app.state.retriever = None


def create_app() -> FastAPI:
    app = FastAPI(title="Knowledge Service", version="0.1.0", lifespan=lifespan)
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(v1_router, prefix="/api/v1")
    return app


app = create_app()