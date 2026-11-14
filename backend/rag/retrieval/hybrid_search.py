
"""Hybrid semantic and BM25 retrieval for KanoonDrishti AI."""

from __future__ import annotations

import math
from typing import Any

from backend.rag.retrieval.keyword_search import KeywordSearch
from backend.rag.retrieval.semantic_search import SemanticSearch
import logging
rag_logger = logging.getLogger("rag")

class HybridSearch:
    """Fuse semantic and keyword rankings using weighted RRF."""

    RRF_K = 60

    def __init__(
        self,
        *,
        semantic_search: SemanticSearch,
        keyword_search: KeywordSearch,
        semantic_weight: float = 0.7,
        keyword_weight: float = 0.3,
    ) -> None:
        if (
            semantic_weight < 0
            or keyword_weight < 0
            or not math.isfinite(semantic_weight)
            or not math.isfinite(keyword_weight)
            or semantic_weight + keyword_weight <= 0
        ):
            raise ValueError("Search weights must be non-negative and non-zero.")

        total = semantic_weight + keyword_weight
        self.semantic_weight = semantic_weight / total
        self.keyword_weight = keyword_weight / total
        self.semantic_search = semantic_search
        self.keyword_search = keyword_search

    async def search(
        self,
        query: str,
        case_id: str | None = None,
        document_id: str | None = None,
        page: int | None = None,
        language: str | None = None,
        document_type: str | None = None,
        tenant_id: str | None = None,
        workspace_id: str | None = None,
        top_k: int = 5,
        score_threshold: float = 0.0,
        allowed_document_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve and fuse authorized semantic and lexical results."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError("case_id is required for case-scoped retrieval.")

        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer.")

        if allowed_document_ids is not None and not allowed_document_ids:
            return []

        rag_logger.info(
            "Executing hybrid search.",
            extra={
                "operation": "hybrid_search",
                "case_id": case_id,
                "top_k": top_k,
            },
        )

        # Semantic retrieval is asynchronous because Qdrant is asynchronous.
        dense_results = await self.semantic_search.search(
            query=query,
            case_id=case_id,
            document_id=document_id,
            allowed_document_ids=allowed_document_ids,
            page=page,
            language=language,
            document_type=document_type,
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            top_k=top_k * 2,
            score_threshold=score_threshold,
        )

        # BM25 operates over the explicitly indexed in-memory chunks.
        lexical_results = self.keyword_search.search(
            query=query,
            case_id=case_id,
            document_id=document_id,
            allowed_document_ids=allowed_document_ids,
            page=page,
            language=language,
            document_type=document_type,
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            top_k=top_k * 2,
        )

        return self.reciprocal_rank_fusion(
            dense_results=dense_results,
            lexical_results=lexical_results,
            top_k=top_k,
        )

    def reciprocal_rank_fusion(
        self,
        dense_results: list[dict[str, Any]],
        lexical_results: list[dict[str, Any]],
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Combine ranked results without mixing different chunks."""

        scores: dict[str, float] = {}
        items: dict[str, dict[str, Any]] = {}

        sources = (
            (dense_results, self.semantic_weight),
            (lexical_results, self.keyword_weight),
        )

        for results, weight in sources:
            seen_in_source: set[str] = set()

            for rank, item in enumerate(results, start=1):
                chunk_id = item.get("chunk_id")

                if not isinstance(chunk_id, str) or not chunk_id:
                    continue

                if chunk_id in seen_in_source:
                    continue

                seen_in_source.add(chunk_id)
                items.setdefault(chunk_id, item)
                scores[chunk_id] = scores.get(chunk_id, 0.0) + (
                    weight / (self.RRF_K + rank)
                )

        ordered_ids = sorted(
            scores,
            key=lambda chunk_id: scores[chunk_id],
            reverse=True,
        )

        fused: list[dict[str, Any]] = []

        for rank, chunk_id in enumerate(ordered_ids[:top_k], start=1):
            result = dict(items[chunk_id])
            result["score"] = scores[chunk_id]
            result["rank"] = rank
            fused.append(result)

        return fused
