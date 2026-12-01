"""Audit and activity history API endpoints."""

from __future__ import annotations

import logging
from typing import Any, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.dependencies import get_current_user, SUPER_ADMIN_ROLE
from backend.core.rate_limit import limiter
from backend.database.models import AuditLog, Case, User
from backend.database.session import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/history", tags=["History"])


@router.get("")
@router.get("/")
@limiter.limit("60/minute")
async def get_history(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    case_id: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve paginated audit history for the authorized user and cases."""
    stmt = select(AuditLog)
    if case_id:
        stmt = stmt.where(AuditLog.resource_id == case_id)
    if (current_user.role or "").strip().upper() != SUPER_ADMIN_ROLE:
        stmt = stmt.where(AuditLog.user_id == current_user.id)

    # Count total
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    # Paginate
    offset = (page - 1) * page_size
    stmt = stmt.order_by(desc(AuditLog.created_at)).offset(offset).limit(page_size)
    result = (await db.execute(stmt)).scalars().all()

    items = []
    for log in result:
        items.append({
            "id": str(log.id),
            "caseId": log.resource_id or "",
            "action": log.action,
            "type": log.resource_type,
            "title": f"{log.action.replace('_', ' ').title()}",
            "href": f"/cases/{log.resource_id}" if log.resource_id else None,
            "detail": str(log.detail) if log.detail else None,
            "caseTitle": None,
            "createdAt": log.created_at.isoformat() if log.created_at else None,
            "userId": str(log.user_id) if log.user_id else None,
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "pageSize": page_size,
        "totalPages": (total + page_size - 1) // page_size if total else 0,
    }
