"""Safe audit-event construction for courtroom workflow operations."""

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import AuditLog


ALLOWED_DETAIL_FIELDS = {
    "evaluation_status",
    "checks_total",
    "checks_failed",
    "checks_warning",
    "turn_count",
    "report_status",
    "research_request_id",
    "evidence_count",
    "graph_count",
    "retrieval_method",
    "outcome",
    "language",
    "agent_id",
    "title",
    "arguments_count",
    "score",
}


def add_courtroom_audit_event(
    db: AsyncSession,
    *,
    user_id: UUID | None,
    case_id: UUID,
    session_id: UUID,
    action: str,
    status: str,
    detail: dict[str, Any] | None = None,
) -> AuditLog:
    """Add an event using identifiers and allowlisted metadata, never user text."""
    safe_detail: dict[str, Any] = {
        "case_id": str(case_id),
        "session_id": str(session_id),
        "status": status,
    }
    for key, value in (detail or {}).items():
        if key in ALLOWED_DETAIL_FIELDS and isinstance(value, (str, int, float, bool, type(None))):
            safe_detail[key] = value
    event = AuditLog(
        user_id=user_id,
        action=action,
        resource_type="courtroom_session",
        resource_id=str(session_id),
        detail=safe_detail,
    )
    db.add(event)
    return event
