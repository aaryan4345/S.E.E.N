"""Error model and handlers. Responses carry a category, a safe message and the request ID."""

from __future__ import annotations

from enum import StrEnum

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.ai.errors import AIError, AIErrorCategory
from app.core.logging import request_id_var


class ErrorCategory(StrEnum):
    VALIDATION = "validation_error"
    NOT_FOUND = "not_found"
    PAYLOAD_TOO_LARGE = "payload_too_large"
    UNSUPPORTED_FILE = "unsupported_file"
    CONSENT_REQUIRED = "consent_required"
    RATE_LIMITED = "rate_limited"
    AI_UNAVAILABLE = "ai_unavailable"
    MAP_REQUIRED = "map_required"
    INSUFFICIENT_DATA = "insufficient_data"
    SERVICE_UNAVAILABLE = "service_unavailable"
    HTTP = "http_error"
    INTERNAL = "internal_error"


class AppError(Exception):
    """An expected failure with a message that is safe to show to the user."""

    def __init__(self, category: ErrorCategory, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.category = category
        self.message = message
        self.status_code = status_code


def _body(category: str, message: str, details: object | None = None) -> dict[str, object]:
    error: dict[str, object] = {
        "category": category,
        "message": message,
        "request_id": request_id_var.get(),
    }
    if details is not None:
        error["details"] = details
    return {"error": error}


async def _app_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    return JSONResponse(_body(exc.category, exc.message), status_code=exc.status_code)


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    # Deliberately omit the rejected input values: they may contain private content.
    details = [
        {"loc": [str(p) for p in err.get("loc", ())], "msg": err.get("msg", "")}
        for err in exc.errors()
    ]
    return JSONResponse(
        _body(ErrorCategory.VALIDATION, "The request was not valid.", details), status_code=422
    )


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    category = ErrorCategory.NOT_FOUND if exc.status_code == 404 else ErrorCategory.HTTP
    message = "Not found." if exc.status_code == 404 else str(exc.detail)
    return JSONResponse(_body(category, message), status_code=exc.status_code)


_AI_STATUS: dict[AIErrorCategory, int] = {
    AIErrorCategory.RATE_LIMITED: 429,
    AIErrorCategory.QUOTA_EXHAUSTED: 429,
    AIErrorCategory.NOT_CONFIGURED: 503,
    AIErrorCategory.AUTH: 503,
    AIErrorCategory.MODEL_UNAVAILABLE: 503,
    AIErrorCategory.TIMEOUT: 504,
}


async def _ai_error(_: Request, exc: Exception) -> JSONResponse:
    """AI failures inside a request (not a job) get their fixed, content-free message, not a 500."""
    assert isinstance(exc, AIError)
    status = _AI_STATUS.get(exc.category, 502)
    return JSONResponse(_body(exc.category.value, exc.user_message), status_code=status)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(AIError, _ai_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    # Unexpected exceptions are handled by RequestContextMiddleware so they keep the request ID.
