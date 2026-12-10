"""Case-scoped status for the RAG and Knowledge Graph services."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.config import get_settings
from backend.core.dependencies import get_current_user
from backend.database.models import Document, DocumentChunk, User
from backend.database.session import get_db
from backend.knowledge_graph.connection import get_neo4j_driver, verify_neo4j_connection

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/cases", tags=["Case AI Services"])


@router.get("/{case_id}/ai-services")
async def get_case_ai_services(
    case_id: UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Report actual service availability for an authorized case workspace."""
    await get_authorized_case(
        case_id=case_id,
        user=current_user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    rows = await db.execute(
        select(Document.status, func.count(Document.id))
        .where(Document.case_id == case_id)
        .group_by(Document.status)
    )
    document_statuses = {str(status or "UNKNOWN").upper(): int(count) for status, count in rows}
    stored_chunks = int(
        await db.scalar(
            select(func.count(DocumentChunk.id)).where(DocumentChunk.case_id == case_id)
        )
        or 0
    )

    state = request.app.state
    settings = get_settings()
    qdrant_client = getattr(state, "qdrant_client", None)
    rag_bootstrap = getattr(state, "rag_bootstrap_status", "initializing")
    rag_index_ready = bool(getattr(state, "rag_index_ready", False))
    embedding_service = getattr(state, "embedding_service", None)
    vector_store_status = "ready" if rag_index_ready and qdrant_client is not None else (
        "initializing" if rag_bootstrap == "initializing" else "unavailable"
    )
    rag_status = "ready" if rag_bootstrap == "ready" and rag_index_ready else rag_bootstrap

    vector_chunks: int | None = None
    if vector_store_status == "ready":
        try:
            from qdrant_client import models
            count = await qdrant_client.count(
                collection_name=settings.qdrant_collection_name,
                count_filter=models.Filter(
                    must=[models.FieldCondition(key="case_id", match=models.MatchValue(value=str(case_id)))]
                ),
                exact=True,
            )
            vector_chunks = int(count.count)
        except Exception as exc:  # report a failed live probe without masking case status
            logger.warning("Case vector index probe failed (%s).", type(exc).__name__)
            vector_store_status = "unavailable"
            rag_status = "unavailable"

    index_consistent = vector_chunks is not None and vector_chunks >= stored_chunks

    graph_enabled = bool(settings.neo4j_enabled)
    graph_status = "disabled"
    graph_nodes: int | None = None
    if graph_enabled:
        graph_status = "unavailable"
        try:
            graph_probe = await verify_neo4j_connection(force_check=True)
            if graph_probe.get("connected") and getattr(state, "knowledge_graph_schema_ready", False):
                graph_status = "ready"
                driver = get_neo4j_driver()
                if driver is not None:
                    async with driver.session(database=settings.neo4j_database) as session:
                        result = await session.run(
                            "MATCH (n {case_id: $case_id}) RETURN count(n) AS total",
                            case_id=str(case_id),
                        )
                        record = await result.single()
                        graph_nodes = int(record["total"]) if record else 0
            elif graph_probe.get("connected"):
                graph_status = "initializing"
        except Exception as exc:
            graph_status = "unavailable"
            logger.warning("Knowledge Graph status probe failed (%s).", type(exc).__name__)

    return {
        "case_id": str(case_id),
        "status": "ready" if rag_status == "ready" and graph_status == "ready" and index_consistent else "degraded",
        "rag": {
            "status": rag_status,
            "embedding_model": getattr(embedding_service, "model_name", None),
            "embedding_dimension": getattr(embedding_service, "dimension", None),
            "vector_database": vector_store_status,
            "indexed_chunks": vector_chunks,
            "stored_chunks": stored_chunks,
            "index_consistent": index_consistent,
            "hybrid_retrieval": "semantic+keyword" if rag_status == "ready" else "unavailable",
        },
        "knowledge_graph": {
            "status": graph_status,
            "database": "neo4j" if graph_status == "ready" else None,
            "case_nodes": graph_nodes,
        },
        "documents": {
            "total": sum(document_statuses.values()),
            "processed": document_statuses.get("PROCESSED", 0),
            "processing": document_statuses.get("PROCESSING", 0),
            "queued": document_statuses.get("UPLOADED", 0),
            "failed": document_statuses.get("FAILED", 0),
            "needs_review": document_statuses.get("REVIEW_REQUIRED", 0),
        },
    }
