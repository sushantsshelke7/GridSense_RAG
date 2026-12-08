from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse
from app.core import metrics
from app.core.security import require_role
from app.retrieval.dense import MODEL_NAME
from app.retrieval.pipeline import ANSWER_AT_OR_ABOVE, REFUSE_BELOW
from app.retrieval.rerank import RERANK_MODEL
from app.schemas.health import HealthOut, ModelInfoOut, ReadyOut

router = APIRouter(tags=["ops"])

@router.get("/metrics", response_class=PlainTextResponse)
def prometheus_metrics(request: Request):
    s = request.app.state
    return metrics.render(s.index_version, type(s.llm).__name__)


@router.get("/health", response_model=HealthOut)          # alive?
def health():
    return {"status": "ok"}


@router.get("/ready", response_model=ReadyOut)           # usable? (index and models loaded)
def ready(request: Request):
    if getattr(request.app.state, "retriever", None) is None:
        raise HTTPException(status_code=503, detail="index not loaded")
    return {"status": "ready"}


@router.get("/model-info", response_model=ModelInfoOut)
@router.get("/index-info", response_model=ModelInfoOut)      # the brief says /index-info, the README says /model-info
def model_info(request: Request, user=Depends(require_role("operator", "engineer", "admin"))):
    s = request.app.state
    return {
        "index_version": s.index_version,
        "chunks": sum(d["chunks"] for d in s.documents),
        "embedding_model": MODEL_NAME,
        "reranker_model": RERANK_MODEL,
        "llm": type(s.llm).__name__,
        "thresholds": {"answer_at_or_above": ANSWER_AT_OR_ABOVE, "refuse_below": REFUSE_BELOW},
    }