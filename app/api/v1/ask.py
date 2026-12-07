import math

from fastapi import APIRouter, Depends, Request

from app.core.security import require_role
from app.generation.answer import answer_question
from app.schemas.ask import AskRequest, AskResponse

router = APIRouter(tags=["ask"])


@router.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, request: Request,
        user=Depends(require_role("engineer", "operator"))):
    # plain `def`, not `async def`: retrieval and reranking are CPU-bound,
    # so FastAPI runs this in a thread pool instead of blocking the event loop.
    s = request.app.state
    a = answer_question(s.retriever, s.llm, body.question, judge=s.judge)    
    return AskResponse(
        question=a.question, answer=a.answer, refused=a.refused, citations=a.citations,
        zone=a.zone, top_score=a.top_score if math.isfinite(a.top_score) else None,
        notes=a.notes, index_version=s.index_version, llm=type(s.llm).__name__,
    )