import json
import logging
import math
import queue
import threading

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from app.core.security import require_role
from app.generation.answer import answer_question
from app.schemas.ask import AskRequest, AskResponse

router = APIRouter(tags=["ask"])
log = logging.getLogger("knowledge")


def _response(a, s) -> AskResponse:
    return AskResponse(
        question=a.question, answer=a.answer, refused=a.refused, reason=a.reason,
        citations=a.citations, zone=a.zone,
        top_score=a.top_score if math.isfinite(a.top_score) else None,
        notes=a.notes, index_version=s.index_version, llm=type(s.llm).__name__,
    )


@router.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, request: Request,
        user=Depends(require_role("engineer", "operator"))):
    # plain `def`, not `async def`: retrieval, reranking and LLM calls block,
    # so FastAPI runs this in a thread pool instead of freezing the event loop.
    s = request.app.state
    a = answer_question(s.retriever, s.llm, body.question, judge=s.judge, checker=s.checker,
                        filters=body.filters)
    return _response(a, s)


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/ask/stream")
def ask_stream(request: Request, question: str = Query(min_length=3, max_length=1000),
               user=Depends(require_role("engineer", "operator"))):
    """Server-sent events: `stage` events while working, then ONE verified `answer`, then `done`.
    Text is only shown after verification, so an answer is never displayed and then withdrawn.
    Browsers' EventSource cannot send an Authorization header, so the React client should use
    fetch() with a streamed body."""
    s = request.app.state
    request_id = getattr(request.state, "request_id", "unknown")

    def events():
        q: queue.Queue = queue.Queue()

        def work():
            try:
                a = answer_question(s.retriever, s.llm, question, judge=s.judge, checker=s.checker,
                                    on_stage=lambda st: q.put(("stage", {"stage": st})))
                q.put(("answer", _response(a, s).model_dump(mode="json")))
            except Exception:
                log.exception("stream failed request_id=%s", request_id)
                q.put(("error", {"code": "internal_error", "message": "internal server error",
                                 "request_id": request_id}))
            finally:
                q.put(None)

        threading.Thread(target=work, daemon=True).start()
        while True:
            try:
                item = q.get(timeout=180)
            except queue.Empty:
                yield _sse("error", {"code": "timeout", "message": "no result in time",
                                     "request_id": request_id})
                break
            if item is None:
                break
            yield _sse(*item)
        yield _sse("done", {})

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})