"""Centralized exception handlers for standardized, secure JSON error responses."""

from __future__ import annotations

import logging
from collections import deque
from datetime import datetime, timezone
from typing import Any
from fastapi import FastAPI, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.core.exceptions import (
    AppError,
    AuthenticationError,
    AuthorizationError,
    ServiceUnavailableError,
)
from backend.core.middleware import get_request_id

logger = logging.getLogger("backend.exceptions")

RECENT_ERRORS: deque[dict[str, Any]] = deque(maxlen=100)


def record_system_error(
    source: str,
    message: str,
    level: str = "critical",
    path: str | None = None,
    details: str | None = None,
) -> None:
    RECENT_ERRORS.appendleft({
        "id": f"err_{int(datetime.now(timezone.utc).timestamp() * 1000)}_{len(RECENT_ERRORS)}",
        "source": source,
        "level": level,
        "message": message,
        "path": path,
        "details": details,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

_STATUS_CODE_TO_ERROR: dict[int, str] = {
    status.HTTP_400_BAD_REQUEST: "bad_request",
    status.HTTP_401_UNAUTHORIZED: "unauthorized",
    status.HTTP_403_FORBIDDEN: "forbidden",
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_405_METHOD_NOT_ALLOWED: "method_not_allowed",
    status.HTTP_409_CONFLICT: "conflict",
    status.HTTP_413_CONTENT_TOO_LARGE: "payload_too_large",
    status.HTTP_422_UNPROCESSABLE_CONTENT: "validation_error",
    status.HTTP_429_TOO_MANY_REQUESTS: "rate_limited",
    status.HTTP_500_INTERNAL_SERVER_ERROR: "internal_server_error",
    status.HTTP_502_BAD_GATEWAY: "bad_gateway",
    status.HTTP_503_SERVICE_UNAVAILABLE: "service_unavailable",
    status.HTTP_504_GATEWAY_TIMEOUT: "gateway_timeout",
}


def _error_response(
    status_code: int,
    detail: str,
    error: str | None = None,
    extra: dict[str, Any] | None = None,
) -> JSONResponse:
    request_id = get_request_id() or "-"
    code = error or _STATUS_CODE_TO_ERROR.get(status_code, "unknown_error")

    content: dict[str, Any] = {
        "detail": detail,
        "error": code,
        "code": code,
        "request_id": request_id,
        "status_code": status_code,
    }
    if extra:
        content.update(extra)

    return JSONResponse(
        status_code=status_code,
        content=content,
        headers={"X-Request-ID": request_id},
    )


async def http_exception_handler(request, exc: StarletteHTTPException) -> JSONResponse:
    """Handle standard HTTP exceptions with consistent error envelopes."""
    detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    headers = getattr(exc, "headers", None) or {}
    if exc.status_code >= 500:
        record_system_error(
            source=f"HTTP {exc.status_code}",
            message=detail,
            level="critical",
            path=str(getattr(request, "url", "-")),
            details=f"Status: {exc.status_code}",
        )
    resp = _error_response(exc.status_code, detail)
    for k, v in headers.items():
        resp.headers[k] = v
    return resp


async def validation_exception_handler(_request, exc: RequestValidationError) -> JSONResponse:
    """Handle request validation errors, normalizing field error mapping."""
    field_errors: dict[str, str] = {}
    first_msg = ""
    for err in exc.errors():
        loc = err.get("loc", ())
        field_name = str(loc[-1]) if loc else "body"
        msg = err.get("msg", "Invalid value")
        if field_name not in field_errors:
            field_errors[field_name] = msg.replace("Value error, ", "")
        if not first_msg:
            first_msg = msg

    detail = first_msg or "Validation error in submitted request parameters."
    sanitized_errors = [
        {"loc": list(err.get("loc", ())), "msg": str(err.get("msg", "")), "type": str(err.get("type", ""))}
        for err in exc.errors()
    ]
    return _error_response(
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail=detail,
        error="validation_error",
        extra={"field_errors": field_errors, "errors": sanitized_errors},
    )


async def app_error_handler(_request, exc: AppError) -> JSONResponse:
    """Handle domain-level AppError exceptions."""
    if isinstance(exc, AuthenticationError):
        return _error_response(status.HTTP_401_UNAUTHORIZED, str(exc.message), "unauthorized")
    if isinstance(exc, AuthorizationError):
        return _error_response(status.HTTP_403_FORBIDDEN, str(exc.message), "forbidden")
    if isinstance(exc, ServiceUnavailableError):
        return _error_response(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc.message), "service_unavailable")
    return _error_response(status.HTTP_400_BAD_REQUEST, str(exc.message), "application_error")


async def sqlalchemy_error_handler(request, exc: SQLAlchemyError) -> JSONResponse:
    """Mask raw database errors while logging the stack trace with request ID."""
    request_id = get_request_id() or "-"
    logger.exception("Database error encountered during request [%s]: %s", request_id, exc)
    record_system_error(
        source="Database (PostgreSQL)",
        message="SQLAlchemy database transaction failure",
        level="critical",
        path=str(getattr(request, "url", "-")),
        details=str(exc)[:250],
    )
    return _error_response(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Database service is temporarily unavailable. Please retry.",
        error="database_error",
    )


async def redis_error_handler(request, exc: RedisError) -> JSONResponse:
    """Handle Redis connectivity errors safely."""
    request_id = get_request_id() or "-"
    logger.exception("Redis error encountered during request [%s]: %s", request_id, exc)
    record_system_error(
        source="Redis Cache",
        message="Redis connection failure",
        level="warning",
        path=str(getattr(request, "url", "-")),
        details=str(exc)[:250],
    )
    return _error_response(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Caching/session service is temporarily unavailable.",
        error="cache_unavailable",
    )


async def connection_refused_handler(request, exc: ConnectionRefusedError) -> JSONResponse:
    """Handle connection refused (e.g. Postgres or Redis down)."""
    request_id = get_request_id() or "-"
    logger.warning("Connection refused during request [%s]: %s", request_id, exc)
    record_system_error(
        source="Backing Infrastructure",
        message="Backing service connection refused",
        level="critical",
        path=str(getattr(request, "url", "-")),
        details=str(exc)[:250],
    )
    return _error_response(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="A backing infrastructure connection was refused. Please ensure services are running.",
        error="connection_refused",
    )


async def generic_exception_handler(request, exc: Exception) -> JSONResponse:
    """Catch-all unhandled 500 handler ensuring request ID tracing and no internal leakage."""
    request_id = get_request_id() or "-"
    logger.exception("Unhandled server exception [%s]: %s", request_id, exc)
    record_system_error(
        source="Application Runtime (Unhandled)",
        message=f"{type(exc).__name__}: {str(exc)}",
        level="critical",
        path=str(getattr(request, "url", "-")),
        details=f"Type: {type(exc).__name__}, RequestID: {request_id}",
    )
    return _error_response(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="An internal server error occurred.",
        error="internal_server_error",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach standard production exception handlers to the FastAPI app."""
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(SQLAlchemyError, sqlalchemy_error_handler)
    app.add_exception_handler(RedisError, redis_error_handler)
    app.add_exception_handler(ConnectionRefusedError, connection_refused_handler)
    app.add_exception_handler(Exception, generic_exception_handler)
