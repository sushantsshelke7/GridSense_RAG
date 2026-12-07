"""One error envelope {code, message, request_id} for every failure."""
import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("knowledge")
CODES = {401: "unauthorized", 403: "forbidden", 404: "not_found", 422: "validation_error",
         503: "unavailable"}


def _envelope(request: Request, status: int, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"code": CODES.get(status, "error" if status < 500 else "internal_error"),
                 "message": message,
                 "request_id": getattr(request.state, "request_id", "unknown")},
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request.state.request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        return _envelope(request, exc.status_code, str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        msg = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())
        return _envelope(request, 422, msg)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        log.exception("unhandled error, request_id=%s", getattr(request.state, "request_id", "?"))
        return _envelope(request, 500, "internal server error")   # never leak internals