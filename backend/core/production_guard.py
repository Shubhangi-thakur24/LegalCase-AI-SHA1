from __future__ import annotations

import logging
import time
import uuid
from typing import Callable

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("backend.production")

_WEAK_SECRETS = {
    "",
    "changeme",
    "secret",
    "super-secret-key",
    "your-secret-key",
    "dev-secret",
    "test-secret",
}


def is_production_env() -> bool:
    from backend.core.config import get_settings

    return get_settings().environment == "production"


def validate_production_settings() -> list[str]:
    """Validate critical security settings before serving production traffic."""
    warnings: list[str] = []
    prod = is_production_env()

    from backend.core.config import get_settings

    settings = get_settings()
    secret = settings.jwt_secret_key.strip()
    if secret.lower() in _WEAK_SECRETS or len(secret) < 32:
        msg = "JWT_SECRET_KEY / SECRET_KEY is missing or shorter than 32 characters."
        if prod:
            raise RuntimeError(f"FATAL [production]: {msg} Generate a 32+ char random secret in .env.")
        warnings.append(msg)

    if prod and not settings.document_encryption_key:
        raise RuntimeError(
            "FATAL [production]: DOCUMENT_ENCRYPTION_KEY must be set for case-file encryption."
        )

    cors = settings.cors_origins.strip()
    if prod and (not cors or "*" in cors):
        raise RuntimeError(
            "FATAL [production]: CORS_ORIGINS must list explicit origins (wildcards '*' are disallowed)."
        )

    db_url = settings.database_url.strip().lower()
    if prod and db_url.startswith("sqlite"):
        warnings.append("Running SQLite in production; PostgreSQL is recommended for multi-worker concurrency.")

    for warning in warnings:
        logger.warning("Production readiness warning: %s", warning)
    return warnings


class ProductionSecurityMiddleware(BaseHTTPMiddleware):
    """Injects X-Request-ID correlation, latency metrics, security headers, and safe 500 JSON errors."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "Unhandled server exception [request_id=%s method=%s path=%s]",
                request_id,
                request.method,
                request.url.path,
            )
            return JSONResponse(
                status_code=500,
                content={
                    "detail": "Internal server error",
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id},
            )

        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time-Ms"] = str(elapsed_ms)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(self), geolocation=()"
        if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data: https:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; connect-src 'self' https: http://127.0.0.1:8000 http://localhost:8000 ws: wss:; frame-ancestors 'none'",
            )
        if is_production_env():
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
        return response


def apply_production_hardening(app: FastAPI) -> None:
    """Attach production middleware, security headers, and startup config validation."""
    validate_production_settings()
    app.add_middleware(ProductionSecurityMiddleware)
