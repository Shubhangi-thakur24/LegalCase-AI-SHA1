"""Production middleware for request tracing, structured logging, and authentication state."""

from __future__ import annotations

import asyncio
import logging
import os
import re
import time
import uuid
from datetime import datetime, timezone
from contextvars import ContextVar
from typing import Callable
from uuid import UUID

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from backend.core.jwt_service import decode_access_token

logger = logging.getLogger("backend.access")
_pending_metric_tasks: set[asyncio.Task[None]] = set()


async def flush_pending_metrics(timeout: float = 3.0) -> None:
    """Await in-flight metrics tasks before disposing the DB engine."""
    if not _pending_metric_tasks:
        return
    pending = list(_pending_metric_tasks)
    await asyncio.wait(pending, timeout=timeout)

# Context variable holding the request ID for the current async execution context
request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")

_SAFE_REQUEST_ID_REGEX = re.compile(r"^[A-Za-z0-9_\-\.]{8,64}$")


def get_request_id() -> str:
    """Return the active request ID from context, or empty string."""
    return request_id_ctx.get()


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Assign, validate, and propagate request IDs through context and headers."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Extract incoming X-Request-ID or X-Correlation-ID if valid, else generate UUID4
        incoming_id = request.headers.get("X-Request-ID") or request.headers.get("X-Correlation-ID") or ""
        incoming_id = incoming_id.strip()

        if incoming_id and _SAFE_REQUEST_ID_REGEX.match(incoming_id):
            request_id = incoming_id
        else:
            request_id = str(uuid.uuid4())

        request.state.request_id = request_id
        token = request_id_ctx.set(request_id)

        try:
            response: Response = await call_next(request)
        finally:
            request_id_ctx.reset(token)

        response.headers["X-Request-ID"] = request_id
        return response


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    """Log structured access events with latency and request context."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        t0 = time.perf_counter()
        request_id = getattr(request.state, "request_id", None) or get_request_id() or "-"

        try:
            response: Response = await call_next(request)
            duration_ms = round((time.perf_counter() - t0) * 1000, 2)
            client_ip = request.client.host if request.client else "-"

            logger.info(
                "HTTP %s %s status=%d duration_ms=%.2f request_id=%s ip=%s",
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
                request_id,
                client_ip,
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                    "request_id": request_id,
                    "client_ip": client_ip,
                },
            )
            return response
        except Exception:
            duration_ms = round((time.perf_counter() - t0) * 1000, 2)
            logger.exception(
                "HTTP %s %s failed after duration_ms=%.2f request_id=%s",
                request.method,
                request.url.path,
                duration_ms,
                request_id,
            )
            raise


async def _persist_api_metric(
    route: str,
    method: str,
    status_code: int,
    duration_ms: float,
    request_id: str,
) -> None:
    try:
        from backend.database.models.api_request_metric import APIRequestMetric
        from backend.database.session import SessionLocal

        async with SessionLocal() as db:
            db.add(
                APIRequestMetric(
                    route=route,
                    method=method,
                    status_code=status_code,
                    duration_ms=duration_ms,
                    request_id=request_id,
                    created_at=datetime.now(timezone.utc),
                )
            )
            await db.commit()
    except Exception as exc:
        logger.warning("API metrics write failed (%s)", type(exc).__name__)


class APIMetricsMiddleware(BaseHTTPMiddleware):
    """Persist low-sensitivity API timing/status metrics without adding response latency."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if not request.url.path.startswith("/api/") or request.url.path.startswith("/api/v1/health"):
            return await call_next(request)
        started = time.perf_counter()
        response = None
        try:
            response = await call_next(request)
            return response
        finally:
            if os.getenv("ENVIRONMENT", "").lower() != "testing":
                route = getattr(request.scope.get("route"), "path", "<unmatched>")[:200]
                duration_ms = round((time.perf_counter() - started) * 1000, 2)
                status_code = response.status_code if response else 500
                request_id = getattr(request.state, "request_id", "-")[:64]
                task = asyncio.create_task(
                    _persist_api_metric(route, request.method[:10], status_code, duration_ms, request_id)
                )
                _pending_metric_tasks.add(task)
                task.add_done_callback(_pending_metric_tasks.discard)


class AuthenticationMiddleware(BaseHTTPMiddleware):
    """Attach authenticated user context to request.state without blocking public routes."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request.state.authenticated = False
        request.state.user_id = None
        request.state.user_role = None
        request.state.auth_error = None

        auth_header = request.headers.get("Authorization") or ""
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
            try:
                payload = decode_access_token(token)
                sub = payload.get("sub")
                if sub:
                    request.state.user_id = UUID(sub)
                    request.state.user_role = payload.get("role", "USER")
                    request.state.authenticated = True
            except Exception as exc:
                request.state.auth_error = type(exc).__name__

        return await call_next(request)
