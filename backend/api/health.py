from __future__ import annotations

import inspect
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.rate_limit import limiter
from backend.database.session import get_db
from backend.knowledge_graph.connection import verify_neo4j_connection
from backend.rag.llm.llm_factory import LLMFactory

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["Health"])
health_root_router = APIRouter(tags=["Health"])


@health_root_router.api_route("/", methods=["GET", "HEAD"])
async def root_health_check() -> dict[str, str]:
    return {"status": "healthy", "service": "LegalCase AI"}


@router.get("")
async def health() -> dict[str, str]:
    return {"status": "healthy"}


@router.get("/live")
async def liveness() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/db")
@limiter.limit("30/minute")
async def database_health(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Verify that the configured database accepts a lightweight query."""
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except Exception as exc:  # noqa: BLE001 - health endpoint must degrade gracefully
        logger.warning("Database health check failed (%s).", type(exc).__name__, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from None


async def _close_llm(llm: Any) -> None:
    """Close provider resources when the implementation exposes a closer."""
    close_method = getattr(llm, "close", None)
    if callable(close_method):
        result = close_method()
        if inspect.isawaitable(result):
            await result
        return

    client = getattr(llm, "client", None)
    client_close = getattr(client, "close", None)
    if callable(client_close):
        result = client_close()
        if inspect.isawaitable(result):
            await result


@router.get("/llm")
@limiter.limit("10/minute")
async def llm_health(request: Request) -> dict[str, Any]:
    """Check configured LLM provider availability with a minimal completion."""
    settings = get_settings()
    env = str(getattr(settings, "environment", "development")).strip().lower()
    provider = (settings.llm_provider or "localai").strip().lower()

    if provider == "huggingface_api":
        model = settings.huggingface_model
    elif provider in {"kk_kodekey", "kodekey", "kodekloud"}:
        model = getattr(settings, "kodekey_model", None) or settings.llm_model or "claude-haiku-5-5"
    elif provider == "localai":
        model = settings.localai_model or settings.llm_model
    else:
        model = settings.llm_model

    llm: Any | None = None
    try:
        llm = LLMFactory.create()
        available = await llm.health_check()
        payload: dict[str, Any] = {
            "status": "healthy" if available else "unhealthy",
            "check": "provider_inference",
            "inference_tested": True,
        }
        if env != "production":
            payload["provider"] = provider
            payload["model"] = model
        return payload
    except Exception as exc:  # noqa: BLE001 - health endpoints must degrade gracefully
        logger.warning(
            "LLM health check failed for provider %s (%s).",
            provider,
            type(exc).__name__,
        )
        payload = {
            "status": "unhealthy",
            "check": "provider_inference",
            "inference_tested": True,
            "error": "LLM provider health check failed. Check server logs and provider configuration.",
        }
        if env != "production":
            payload["provider"] = provider
            payload["model"] = model
        return payload
    finally:
        if llm is not None:
            try:
                await _close_llm(llm)
            except Exception:  # noqa: BLE001
                logger.warning(
                    "Failed to close LLM health-check client for provider %s.",
                    provider,
                    exc_info=True,
                )


@router.get("/redis")
@limiter.limit("30/minute")
async def redis_health(request: Request) -> dict[str, str]:
    client = getattr(request.app.state, "redis_client", None)
    if client is None:
        return {"status": "unavailable", "redis": "not initialized"}
    try:
        ok = await client.ping()
        return {
            "status": "healthy" if ok else "unhealthy",
            "redis": "reachable" if ok else "not reachable",
        }
    except Exception as exc:  # noqa: BLE001 - degrade gracefully
        logger.warning("Redis health check failed (%s: %s).", type(exc).__name__, exc)
        return {"status": "unhealthy", "redis": "connection failed"}


@router.get("/qdrant")
@limiter.limit("30/minute")
async def qdrant_health(request: Request) -> dict[str, str]:
    client = getattr(request.app.state, "qdrant_client", None)
    if client is None:
        return {"status": "unavailable", "qdrant": "not initialized"}
    try:
        await client.get_collections()
        return {"status": "healthy", "qdrant": "reachable"}
    except Exception as exc:  # noqa: BLE001 - degrade gracefully
        logger.warning("Qdrant health check failed (%s).", type(exc).__name__, exc_info=True)
        return {"status": "unhealthy", "qdrant": "connection failed"}


@router.get("/neo4j")
@limiter.limit("30/minute")
async def neo4j_health(request: Request) -> dict[str, Any]:
    info = await verify_neo4j_connection()
    if not info.get("connected", False):
        return {
            "status": "unavailable",
            "neo4j": {"connected": False, "reason": "Neo4j unavailable"},
        }
    return {
        "status": "healthy",
        "neo4j": {"connected": True, "checked_at": info.get("checked_at")},
    }
