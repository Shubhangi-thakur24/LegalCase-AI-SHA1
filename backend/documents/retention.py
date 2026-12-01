"""Document retention policies, lifecycle management, and secure cleanup workflows."""

from __future__ import annotations

import logging
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import AuditLog, Document, DocumentChunk
from backend.documents.storage import STORAGE_DIR, check_storage_containment

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DocumentRetentionPolicy:
    """Configurable document and evidence retention guidelines."""

    active_case_retention_days: int | None = None  # Retained indefinitely while active
    closed_case_retention_days: int = 365  # 1 year after case status=CLOSED
    failed_upload_retention_hours: int = 24  # Prune aborted/failed files after 24h
    orphan_storage_file_retention_hours: int = 24  # Prune unindexed disk files after 24h
    audit_log_retention_days: int = 730  # 2 years immutable compliance audit trail


DEFAULT_RETENTION_POLICY = DocumentRetentionPolicy()


def get_retention_policy_summary() -> dict[str, Any]:
    """Return the active document retention standards and privacy parameters."""
    return {
        "status": "active",
        "policy": asdict(DEFAULT_RETENTION_POLICY),
        "privacy_standards": {
            "encryption_in_transit": "TLS 1.3 / HTTPS enforced with Secure HttpOnly SameSite cookies",
            "encryption_at_rest": "Encrypted filesystem / volume storage with UUID randomization",
            "access_logging": "Structured request tracing with credential & PII redaction",
            "signed_urls": "HMAC-SHA256 time-limited (15-60 min) tamper-proof download tokens",
            "tenant_isolation": "Case-level RBAC and scoped vector/lexical retrieval post-filtering",
        },
    }


async def cleanup_orphan_storage_files(
    db: Any,
    storage_dir: Path | None = None,
    max_age_hours: int = 24,
) -> int:
    """Find and safely remove disk files in storage not mapped to any active Document row."""
    target_dir = storage_dir or STORAGE_DIR
    if not target_dir.is_dir():
        return 0

    all_stored_paths_result = await db.scalars(select(Document.storage_path))
    active_paths = {Path(p).resolve() for p in all_stored_paths_result.all() if p}

    now = time.time()
    cutoff_time = now - (max_age_hours * 3600)
    removed_count = 0

    for file_path in target_dir.iterdir():
        if not file_path.is_file() or file_path.name.startswith("."):
            continue
        try:
            resolved = check_storage_containment(file_path, target_dir)
            if resolved in active_paths:
                continue
            # Check modification age
            mtime = resolved.stat().st_mtime
            if mtime < cutoff_time:
                resolved.unlink(missing_ok=True)
                removed_count += 1
                logger.info("Purged orphan document storage file: %s", resolved.name)
        except Exception as exc:
            logger.warning("Error evaluating orphan file %s: %s", file_path.name, exc)

    return removed_count


async def cleanup_failed_documents(
    db: Any,
    max_age_hours: int = 24,
) -> int:
    """Purge documents stuck in FAILED status older than max_age_hours along with their files."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
    failed_docs = (
        await db.scalars(
            select(Document).where(
                Document.status == "FAILED",
                Document.created_at < cutoff,
            )
        )
    ).all()

    purged_count = 0
    for doc in failed_docs:
        if doc.storage_path:
            try:
                p = Path(doc.storage_path).resolve()
                check_storage_containment(p, STORAGE_DIR)
                p.unlink(missing_ok=True)
            except Exception:
                pass
        await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
        await db.delete(doc)
        purged_count += 1

    if purged_count > 0:
        await db.commit()
        logger.info("Purged %d expired failed documents", purged_count)

    return purged_count
