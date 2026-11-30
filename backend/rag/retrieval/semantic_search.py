"""Asynchronous semantic retrieval for LegalCase AI."""
from __future__ import annotations

import asyncio
import logging
import math
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from backend.rag.embeddings.embedding_service import EmbeddingService
from backend.vectorstore.qdrant_store import QdrantStore

rag_logger = logging.getLogger("rag")


class SemanticSearch:
    """Retrieve relevant chunks using dense vector similarity."""

    def __init__(
        self,
        *,
        embedding_service: EmbeddingService,
        qdrant_store: QdrantStore,
    ) -> None:
        self.embedding_service = embedding_service
        self.qdrant_store = qdrant_store

    async def search(
        self,
        query: str,
        case_id: str | None = None,
        document_id: str | None = None,
        allowed_document_ids: set[str] | None = None,
        page: int | None = None,
        language: str | None = None,
        document_type: str | None = None,
        tenant_id: str | None = None,
        workspace_id: str | None = None,
        top_k: int = 5,
        score_threshold: float = 0.0,
    ) -> list[dict[str, Any]]:
        """Embed a query and search only within its authorized scope."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError("case_id is required for semantic search.")

        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer.")

        if (
            isinstance(score_threshold, bool)
            or not isinstance(score_threshold, (int, float))
            or not math.isfinite(score_threshold)
            or not 0.0 <= score_threshold <= 1.0
        ):
            raise ValueError("score_threshold must be between 0.0 and 1.0.")

        if allowed_document_ids is not None:
            if not allowed_document_ids:
                return []
            if any(
                not isinstance(doc_id, str) or not doc_id.strip()
                for doc_id in allowed_document_ids
            ):
                raise ValueError(
                    "allowed_document_ids must contain non-empty strings."
                )

        normalized_case_id = case_id.strip()

        rag_logger.info(
            "Executing semantic search.",
            extra={
                "operation": "semantic_search",
                "case_id": normalized_case_id,
                "top_k": top_k,
            },
        )

        # Offload CPU/GPU PyTorch encoding to avoid blocking the event loop
        query_vector = await asyncio.to_thread(
            self.embedding_service.embed_query, query.strip()
        )

        if not query_vector or any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for value in query_vector
        ):
            raise ValueError("Embedding service returned an invalid vector.")

        # Validate the collection and dimension before searching.
        await self.qdrant_store.initialize()

        results = await self.qdrant_store.search(
            query_vector=list(query_vector),
            top_k=top_k,
            case_id=normalized_case_id,
            document_id=document_id,
            allowed_document_ids=(
                sorted(allowed_document_ids)
                if allowed_document_ids is not None
                else None
            ),
            page=page,
            language=language,
            document_type=document_type,
            tenant_id=tenant_id,
            workspace_id=workspace_id,
        )

        safe_results: list[dict[str, Any]] = []

        for item in results:
            if not isinstance(item, dict):
                continue

            if str(item.get("case_id", "")) != normalized_case_id:
                continue

            result_document_id = str(item.get("document_id", ""))

            if document_id is not None and result_document_id != document_id:
                continue

            if (
                allowed_document_ids is not None
                and result_document_id not in allowed_document_ids
            ):
                continue

            text = item.get("text")
            score = item.get("score")

            if not isinstance(text, str) or not text.strip():
                continue

            if (
                isinstance(score, bool)
                or not isinstance(score, (int, float))
                or not math.isfinite(score)
                or score < score_threshold
            ):
                continue

            safe_results.append(item)

        return safe_results


