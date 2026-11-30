
"""Hybrid semantic and BM25 retrieval for LegalCase AI."""

from __future__ import annotations

import asyncio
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
        semantic_search: SemanticSearch | None = None,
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

        # Concurrently execute semantic retrieval and lexical BM25 search
        dense_results: list[dict[str, Any]] = []
        dense_error: Exception | None = None
        lexical_results: list[dict[str, Any]] = []

        has_loop = False
        try:
            asyncio.get_running_loop()
            has_loop = True
        except RuntimeError:
            has_loop = False

        if has_loop and self.semantic_search is not None:
            async def _run_dense() -> tuple[list[dict[str, Any]], Exception | None]:
                try:
                    return await self.semantic_search.search(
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
                    ), None
                except Exception as exc:
                    rag_logger.warning("Semantic search failed or Qdrant unavailable: %s", exc)
                    return [], exc

            async def _run_lexical() -> list[dict[str, Any]]:
                return await asyncio.to_thread(
                    self.keyword_search.search,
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

            (dense_results, dense_error), lexical_results = await asyncio.gather(
                _run_dense(),
                _run_lexical(),
            )
        else:
            if self.semantic_search is not None:
                try:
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
                except Exception as exc:
                    rag_logger.warning("Semantic search failed or Qdrant unavailable: %s", exc)
                    dense_error = exc
                    dense_results = []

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

        if dense_error is not None and not lexical_results:
            raise RuntimeError(
                f"Hybrid search failed: dense retrieval encountered error ({dense_error}) "
                "and lexical index returned no results."
            )

        return self.reciprocal_rank_fusion(
            dense_results=dense_results,
            lexical_results=lexical_results,
            top_k=top_k,
            query=query,
        )

    def reciprocal_rank_fusion(
        self,
        dense_results: list[dict[str, Any]],
        lexical_results: list[dict[str, Any]],
        top_k: int = 5,
        query: str | None = None,
    ) -> list[dict[str, Any]]:
        """Combine and rerank results with legal-aware evidence scoring."""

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

        # Legal relevance boost and evidence reranking if query is provided
        if query and isinstance(query, str) and query.strip():
            import re
            low_query = query.lower()
            query_sections = set(re.findall(r"\b(?:section|sec\.|article|art\.)\s*(\d+[a-z]?)\b", low_query))
            query_keywords = {
                w for w in re.findall(r"\b[a-z]{4,}\b", low_query)
                if w not in {"what", "when", "where", "which", "this", "that", "with", "from", "have", "case"}
            }

            seen_pages: dict[str, int] = {}
            for chunk_id, item in items.items():
                text = str(item.get("text") or "").lower()
                doc_id = str(item.get("document_id") or "")
                page = str(item.get("page_number") or item.get("page") or "1")
                doc_page_key = f"{doc_id}:{page}"

                boost = 0.0
                # 1. Exact section/statute match
                if any(sec in text for sec in query_sections):
                    boost += 0.020

                # 2. Term overlap boost
                if query_keywords:
                    overlap = sum(1 for kw in query_keywords if kw in text)
                    boost += min(0.015, overlap * 0.003)

                # 3. Informative density bonus (penalize tiny boilerplate fragments < 60 chars)
                text_len = len(text.strip())
                if 120 <= text_len <= 3500:
                    boost += 0.005
                elif text_len < 60:
                    boost -= 0.010

                # 4. Diversity penalty for excessive chunks from the same page
                count_on_page = seen_pages.get(doc_page_key, 0)
                if count_on_page > 0:
                    boost -= min(0.008, count_on_page * 0.003)
                seen_pages[doc_page_key] = count_on_page + 1

                scores[chunk_id] = scores.get(chunk_id, 0.0) + boost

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


