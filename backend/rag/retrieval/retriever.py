
"""Case-scoped asynchronous retrieval for KanoonDrishti AI."""

from __future__ import annotations

from typing import Any

from backend.rag.retrieval.hybrid_search import HybridSearch


class Retriever:
    """Retrieve evidence from backend-authorized case documents."""

    def __init__(self, *, hybrid_search: HybridSearch) -> None:
        self.hybrid_search = hybrid_search

    async def retrieve(
        self,
        *,
        query: str,
        case_id: str,
        allowed_document_ids: set[str],
        top_k: int = 5,
        tenant_id: str | None = None,
        workspace_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve and validate evidence for a single authorized case."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError("Case ID cannot be empty.")

        if not isinstance(allowed_document_ids, set):
            raise TypeError("allowed_document_ids must be a set.")

        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer.")

        if any(
            not isinstance(doc_id, str) or not doc_id.strip()
            for doc_id in allowed_document_ids
        ):
            raise ValueError(
                "allowed_document_ids must contain non-empty strings."
            )

        if not allowed_document_ids:
            return []

        normalized_case_id = case_id.strip()

        results = await self.hybrid_search.search(
            query=query.strip(),
            case_id=normalized_case_id,
            allowed_document_ids=allowed_document_ids,
            tenant_id=tenant_id,
            workspace_id=workspace_id,
            top_k=top_k,
        )

        if not isinstance(results, list):
            raise TypeError("HybridSearch.search() must return a list.")

        safe_results: list[dict[str, Any]] = []

        for item in results:
            if not isinstance(item, dict):
                continue

            if str(item.get("case_id", "")) != normalized_case_id:
                continue

            document_id = item.get("document_id")

            if not isinstance(document_id, str):
                continue

            if document_id not in allowed_document_ids:
                continue

            text = item.get("text")

            if not isinstance(text, str) or not text.strip():
                continue

            if (
                tenant_id is not None
                and str(item.get("tenant_id", "")) != tenant_id
            ):
                continue

            if (
                workspace_id is not None
                and str(item.get("workspace_id", "")) != workspace_id
            ):
                continue

            safe_results.append(item)

            if len(safe_results) >= top_k:
                break

        return safe_results
