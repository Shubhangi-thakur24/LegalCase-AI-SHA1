"""Knowledge graph endpoints scoped to cases."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import User
from backend.database.session import get_db
from backend.knowledge_graph.router import _build_case_subgraph_from_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/cases", tags=["Case Knowledge Graph"])


@router.get(
    "/{case_id}/knowledge-graph",
    status_code=status.HTTP_200_OK,
)
@router.get(
    "/{case_id}/graph",
    status_code=status.HTTP_200_OK,
)
@limiter.limit("30/minute")
async def get_case_graph(
    request: Request,
    case_id: UUID,
    limit: int = Query(100, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve the knowledge graph visualization for an authorized case."""
    case = await get_authorized_case(case_id=case_id, user=user, db=db)
    return await _build_case_subgraph_from_db(db=db, case_id=case_id, case=case, limit=limit)
