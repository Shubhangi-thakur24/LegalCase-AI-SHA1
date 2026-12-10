"""Readiness and health check endpoints."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.database.session import get_db
from backend.knowledge_graph.connection import verify_neo4j_connection

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health Readiness"])


@router.get("/ready")
@router.get("/healthz")
async def readiness_probe(request: Request, db: AsyncSession = Depends(get_db)) -> JSONResponse:
    """Return 503 until the configured core services accept a lightweight probe."""
    checks: Dict[str, str] = {}

    async def probe(name: str, operation: Any) -> None:
        try:
            await asyncio.wait_for(operation(), timeout=4)
            checks[name] = "healthy"
        except Exception as exc:
            logger.warning("Readiness probe %s failed (%s).", name, type(exc).__name__)
            checks[name] = "unavailable"

    async def missing_service() -> None:
        raise RuntimeError("service client is not initialized")

    redis = getattr(request.app.state, "redis_client", None)
    qdrant = getattr(request.app.state, "qdrant_client", None)
    probes = [
        probe("database", lambda: db.execute(text("SELECT 1"))),
        probe("redis", redis.ping if redis is not None else missing_service),
        probe("qdrant", qdrant.get_collections if qdrant is not None else missing_service),
    ]
    if get_settings().neo4j_enabled:
        async def check_neo4j() -> None:
            if not (await verify_neo4j_connection(force_check=True)).get("connected"):
                raise RuntimeError("Neo4j is unavailable")

        probes.append(probe("neo4j", check_neo4j))
        if not getattr(request.app.state, "knowledge_graph_schema_ready", False):
            checks["neo4j_schema"] = "unavailable"
    else:
        checks["neo4j"] = "disabled"

    # A reachable Qdrant server alone is not enough: the embedding model and
    # collection schema must also be initialized before retrieval is ready.
    if get_settings().environment == "testing":
        checks["rag"] = "disabled"
    elif getattr(request.app.state, "rag_bootstrap_status", None) != "ready" or not getattr(
        request.app.state, "rag_index_ready", False
    ):
        checks["rag"] = "unavailable"
    else:
        checks["rag"] = "healthy"

    await asyncio.gather(*probes)
    ready = all(value in {"healthy", "disabled"} for value in checks.values())
    return JSONResponse(
        status_code=200 if ready else 503,
        content={"status": "ready" if ready else "degraded", "checks": checks},
    )
