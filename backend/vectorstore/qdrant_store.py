
"""Shared asynchronous Qdrant store for the entire backend."""

from typing import Any
from uuid import UUID

from qdrant_client import AsyncQdrantClient

from backend.vectorstore.qdrant_client import ensure_collection
from backend.vectorstore.qdrant_service import (
    delete_case_chunks,
    delete_document_chunks,
    search_chunks,
    upsert_chunk,
)


class QdrantStore:
    """Common vector store interface for backend services and RAG."""

    def __init__(
        self,
        client: AsyncQdrantClient,
        vector_size: int,
    ) -> None:
        if (
            isinstance(vector_size, bool)
            or not isinstance(vector_size, int)
            or vector_size <= 0
        ):
            raise ValueError("vector_size must be a positive integer.")

        self.client = client
        self.vector_size = vector_size
        self._initialized: bool = False

    async def initialize(self) -> None:
        """Validate or initialize the shared Qdrant collection."""
        if self._initialized:
            return
        await ensure_collection(
            client=self.client,
            vector_size=self.vector_size,
        )
        self._initialized = True

    async def add_chunk(
        self,
        *,
        chunk_id: UUID,
        document_id: UUID,
        case_id: UUID,
        chunk_index: int,
        text: str,
        vector: list[float],
        page_number: int | None = None,
        metadata: dict[str, Any] | None = None,
        model_name: str | None = None,
        model_version: str | None = None,
    ) -> None:
        """Insert or update an embedded legal-document chunk."""
        await upsert_chunk(
            self.client,
            chunk_id=chunk_id,
            document_id=document_id,
            case_id=case_id,
            chunk_index=chunk_index,
            text=text,
            vector=vector,
            page_number=page_number,
            metadata=metadata,
            model_name=model_name,
            model_version=model_version,
        )

    async def search(
        self,
        *,
        query_vector: list[float],
        top_k: int = 5,
        case_id: UUID | str | None = None,
        document_id: UUID | str | None = None,
        allowed_document_ids: list[UUID | str] | None = None,
        page: int | None = None,
        language: str | None = None,
        document_type: str | None = None,
        tenant_id: UUID | str | None = None,
        workspace_id: UUID | str | None = None,
    ) -> list[dict[str, Any]]:
        """Run filtered semantic search and return normalized results."""
        points = await search_chunks(
            self.client,
            query_vector=query_vector,
            limit=top_k,
            case_id=case_id,
            document_id=document_id,
            allowed_document_ids=allowed_document_ids,
            page_number=page,
            language=language,
            document_type=document_type,
            tenant_id=tenant_id,
            workspace_id=workspace_id,
        )

        results: list[dict[str, Any]] = []

        for point in points:
            payload = dict(point.payload or {})

            results.append(
                {
                    "chunk_id": payload.get(
                        "chunk_id", str(point.id)
                    ),
                    "document_id": payload.get("document_id"),
                    "case_id": payload.get("case_id"),
                    "chunk_index": payload.get("chunk_index"),
                    "page_number": payload.get("page_number"),
                    "text": payload.get("text", ""),
                    "language": payload.get("language"),
                    "document_type": payload.get("document_type"),
                    "tenant_id": payload.get("tenant_id"),
                    "workspace_id": payload.get("workspace_id"),
                    "metadata": payload.get("metadata", {}),
                    "score": float(point.score or 0.0),
                }
            )

        return results

    async def delete_document(
        self,
        document_id: UUID,
        case_id: UUID | str | None = None,
    ) -> None:
        """Delete all vectors associated with a document."""
        await self.initialize()
        await delete_document_chunks(
            self.client,
            document_id=document_id,
            case_id=case_id,
        )

    async def delete_by_case_id(
        self,
        case_id: UUID | str,
    ) -> None:
        """Delete all vectors associated with a case to purge stale indexes."""
        await self.initialize()
        await delete_case_chunks(
            self.client,
            case_id=case_id,
        )
