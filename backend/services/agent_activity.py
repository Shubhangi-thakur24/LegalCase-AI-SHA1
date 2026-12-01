"""Safe agent activity recording for audit history and real-time intelligence feeds."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from backend.database.models import AuditLog

logger = logging.getLogger(__name__)


async def record_agent_activity(
    db: AsyncSession | None,
    *,
    user_id: UUID | str | None,
    case_id: UUID | str | None,
    agent_id: str,
    action: str,
    title: str,
    detail: dict[str, Any] | None = None,
    resource_id: str | None = None,
) -> AuditLog | None:
    """Record an agent activity event to PostgreSQL AuditLog."""
    if db is None:
        return None
    try:
        u_uuid: UUID | None = None
        if isinstance(user_id, UUID):
            u_uuid = user_id
        elif user_id:
            try:
                u_uuid = UUID(str(user_id))
            except (ValueError, TypeError, AttributeError):
                u_uuid = None

        c_str = str(case_id) if case_id else None
        payload: dict[str, Any] = {
            "agent_id": str(agent_id)[:60],
            "title": str(title)[:200],
            "case_id": c_str,
        }
        if detail:
            for k, v in detail.items():
                if isinstance(v, str):
                    payload[k] = v[:250]
                elif isinstance(v, (int, float, bool, list, dict, type(None))):
                    payload[k] = v

        entry = AuditLog(
            user_id=u_uuid,
            action=str(action)[:100],
            resource_type="agent",
            resource_id=(str(resource_id)[:200] if resource_id else c_str),
            detail=payload,
        )

        # Use savepoint / nested transaction if available to isolate audit logging
        if hasattr(db, "begin_nested"):
            async with db.begin_nested():
                db.add(entry)
                if hasattr(db, "flush"):
                    await db.flush()
        else:
            db.add(entry)
            if hasattr(db, "flush"):
                await db.flush()

        return entry
    except Exception as exc:  # noqa: BLE001
        logger.debug("Failed to record agent audit event (%s): %s", action, exc)
        return None
