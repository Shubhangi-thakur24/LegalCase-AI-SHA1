"""Automatic detection and self-healing remediation for system and pipeline alerts."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.exception_handlers import RECENT_ERRORS
from backend.database.models import Document
from backend.database.session import SessionLocal
from backend.knowledge_graph.connection import verify_neo4j_connection

logger = logging.getLogger(__name__)

_REMEDIATION_LOCK = asyncio.Lock()
_LAST_RUN_MONOTONIC: float = 0.0
_LAST_REPORT: dict[str, Any] = {
    "ran_at": None,
    "attempted": 0,
    "fixed": 0,
    "failed": 0,
    "actions": [],
}


def get_last_remediation_report() -> dict[str, Any]:
    """Return a copy of the most recent auto-remediation cycle report."""
    return {
        **_LAST_REPORT,
        "actions": list(_LAST_REPORT.get("actions", [])),
    }


def _prune_recent_errors(*, sources: set[str] | None = None, path_substring: str | None = None) -> int:
    """Remove resolved alerts from the in-memory runtime error buffer."""
    removed = 0
    kept = []
    for entry in list(RECENT_ERRORS):
        src = entry.get("source")
        path = str(entry.get("path") or "")
        msg = str(entry.get("message") or "")
        matches_source = bool(sources and src in sources)
        matches_path = bool(path_substring and (path_substring in path or path_substring in msg))
        if matches_source or matches_path:
            removed += 1
        else:
            kept.append(entry)
    if removed:
        RECENT_ERRORS.clear()
        RECENT_ERRORS.extend(kept)
    return removed


async def _heal_infrastructure(app_state: Any, actions: list[dict[str, Any]]) -> None:
    """Verify and reconnect recoverable backing services (Redis, Qdrant, Neo4j)."""
    if app_state is not None:
        # 1. Redis reconnect
        try:
            from backend.core.redis_client import check_redis_connection, create_redis_client

            redis_client = getattr(app_state, "redis_client", None)
            redis_ok = bool(redis_client and await check_redis_connection(redis_client))
            if not redis_ok:
                new_redis = create_redis_client()
                if await check_redis_connection(new_redis):
                    app_state.redis_client = new_redis
                    app_state.redis_available = True
                    _prune_recent_errors(sources={"Redis Service"})
                    actions.append({
                        "source": "Redis Service",
                        "target": "redis_cluster",
                        "status": "fixed",
                        "detail": "Reconnected Redis client and restored health.",
                    })
            else:
                app_state.redis_available = True
                _prune_recent_errors(sources={"Redis Service"})
        except Exception as exc:
            logger.debug("Redis auto-remediation skipped: %s", exc)

        # 2. Qdrant reconnect
        try:
            from backend.vectorstore.qdrant_client import check_qdrant_connection, create_qdrant_client

            qdrant_client = getattr(app_state, "qdrant_client", None)
            qdrant_ok = bool(qdrant_client and await check_qdrant_connection(qdrant_client))
            if not qdrant_ok:
                new_qdrant = create_qdrant_client()
                if await check_qdrant_connection(new_qdrant):
                    app_state.qdrant_client = new_qdrant
                    app_state.qdrant_available = True
                    _prune_recent_errors(sources={"Qdrant Vector Store"})
                    actions.append({
                        "source": "Qdrant Vector Store",
                        "target": "qdrant",
                        "status": "fixed",
                        "detail": "Reconnected Qdrant client and restored semantic retrieval.",
                    })
            else:
                app_state.qdrant_available = True
                _prune_recent_errors(sources={"Qdrant Vector Store"})
        except Exception as exc:
            logger.debug("Qdrant auto-remediation skipped: %s", exc)

    # 3. Neo4j verification
    try:
        kg = await verify_neo4j_connection()
        if kg.get("connected"):
            _prune_recent_errors(sources={"Neo4j Knowledge Graph"})
    except Exception as exc:
        logger.debug("Neo4j auto-remediation check skipped: %s", exc)


async def _heal_failed_documents(
    app_state: Any,
    db: AsyncSession,
    actions: list[dict[str, Any]],
) -> None:
    """Automatically reprocess failed documents whose source files exist on disk."""
    from backend.documents.processing_service import process_stored_document
    from backend.documents.storage import get_document_local_path

    stmt = (
        select(Document)
        .where(or_(Document.status.ilike("%fail%"), Document.status.ilike("%error%")))
        .order_by(desc(Document.created_at))
        .limit(10)
    )
    failed_docs = (await db.execute(stmt)).scalars().all()
    if not failed_docs:
        return

    emb = getattr(app_state, "embedding_service", None) if app_state is not None else None
    qstore = getattr(app_state, "qdrant_store", None) if app_state is not None else None
    kw = getattr(app_state, "keyword_search", None) if app_state is not None else None
    use_indexing = all(s is not None for s in (emb, qstore, kw))

    for doc in failed_docs:
        meta = dict(doc.processing_metadata or {})
        errors = meta.get("errors") or []
        err_sig = str(errors[0])[:200] if errors else str(doc.status)
        prev_sig = meta.get("autoHealErrorSig")
        attempts = int(meta.get("autoHealAttempts") or 0)

        # Retry at most twice for the identical failure signature; reset when error changes.
        if prev_sig == err_sig and attempts >= 2:
            continue
        if prev_sig != err_sig:
            attempts = 0

        try:
            local_path = get_document_local_path(doc.storage_path)
            if not Path(local_path).is_file():
                doc.processing_metadata = {
                    **meta,
                    "autoHealAttempts": 2,
                    "autoHealErrorSig": err_sig,
                    "autoHealSkippedReason": "source_file_missing",
                }
                await db.commit()
                actions.append({
                    "source": "Document Ingestion Pipeline",
                    "target": str(doc.id),
                    "status": "skipped",
                    "detail": f"File '{doc.filename}' is missing from disk.",
                })
                continue
        except Exception as path_exc:
            logger.debug("Auto-heal path check failed for %s: %s", doc.id, path_exc)
            continue

        try:
            from backend.api.documents import _classification_service, _entity_service

            processed = await process_stored_document(
                document_id=doc.id,
                db=db,
                embedding_service=emb if use_indexing else None,
                qdrant_store=qstore if use_indexing else None,
                keyword_search=kw if use_indexing else None,
                classification_service=_classification_service(),
                entity_service=_entity_service(),
            )
            _prune_recent_errors(path_substring=str(doc.id))
            actions.append({
                "source": "Document Ingestion Pipeline",
                "target": str(doc.id),
                "status": "fixed" if processed.status != "FAILED" else "failed",
                "detail": f"'{doc.filename}' reprocessed -> {processed.status} ({processed.document_type or 'classified'}).",
            })
        except Exception as exc:
            await db.rollback()
            fresh = await db.scalar(select(Document).where(Document.id == doc.id))
            if fresh is not None:
                fresh_meta = dict(fresh.processing_metadata or {})
                fresh_err = (fresh_meta.get("errors") or [str(exc)])[0]
                fresh.processing_metadata = {
                    **fresh_meta,
                    "autoHealAttempts": attempts + 1,
                    "autoHealErrorSig": str(fresh_err)[:200],
                    "autoHealedAt": datetime.now(timezone.utc).isoformat(),
                }
                await db.commit()
            actions.append({
                "source": "Document Ingestion Pipeline",
                "target": str(doc.id),
                "status": "failed",
                "detail": f"Reprocess retry failed for '{doc.filename}': {exc}",
            })


async def auto_remediate_system_alerts(
    app_state: Any = None,
    db: AsyncSession | None = None,
    *,
    force: bool = False,
    min_interval_sec: float = 15.0,
) -> dict[str, Any]:
    """Scan recoverable errors/alerts and fix them automatically."""
    global _LAST_RUN_MONOTONIC, _LAST_REPORT

    now_mono = time.monotonic()
    if not force and (now_mono - _LAST_RUN_MONOTONIC) < min_interval_sec:
        return get_last_remediation_report()

    async with _REMEDIATION_LOCK:
        now_mono = time.monotonic()
        if not force and (now_mono - _LAST_RUN_MONOTONIC) < min_interval_sec:
            return get_last_remediation_report()

        actions: list[dict[str, Any]] = []
        await _heal_infrastructure(app_state, actions)

        if db is not None:
            await _heal_failed_documents(app_state, db, actions)
        else:
            async with SessionLocal() as owned_db:
                await _heal_failed_documents(app_state, owned_db, actions)

        fixed = sum(1 for a in actions if a["status"] == "fixed")
        failed = sum(1 for a in actions if a["status"] == "failed")
        report = {
            "ran_at": datetime.now(timezone.utc).isoformat(),
            "attempted": len(actions),
            "fixed": fixed,
            "failed": failed,
            "actions": actions,
        }
        _LAST_RUN_MONOTONIC = time.monotonic()
        _LAST_REPORT = report
        if fixed:
            logger.info("Auto-remediation fixed %d alert(s): %s", fixed, [a["target"] for a in actions if a["status"] == "fixed"])
        return report


async def scheduled_alert_remediation(app: Any, interval_seconds: float = 60.0) -> None:
    """Periodic background self-healing loop for failed documents and transient outages."""
    await asyncio.sleep(3)
    while True:
        try:
            await auto_remediate_system_alerts(getattr(app, "state", None), force=True)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Scheduled alert remediation cycle failed: %s", exc)
        await asyncio.sleep(interval_seconds)
