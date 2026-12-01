"""Readiness and health check endpoints."""

from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health Readiness"])


@router.get("/ready")
@router.get("/healthz")
async def readiness_probe(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Kubernetes/container readiness check verifying core subsystem health."""
    db_ok = False
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:
        logger.warning("Readiness probe db check failed: %s", exc)

    return {
        "status": "ready" if db_ok else "degraded",
        "database": "connected" if db_ok else "unreachable",
    }
