"""Vector indexing and similarity search for legal document chunks."""

import math
from uuid import UUID

from qdrant_client import AsyncQdrantClient, models

from backend.core.config import get_settings


def _validate_vector(vector: list[float] | tuple[float, ...]) -> list[float]:
    """Validate and normalize a dense embedding vector."""
    if not isinstance(vector, (list, tuple)) or not vector:
        raise ValueError("vector must be a non-empty list or tuple")

    result = []
    for index, value in enumerate(vector):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"vector[{index}] must be numeric")
        if not math.isfinite(value):
            raise ValueError(f"vector[{index}] must be finite")
        result.append(float(value))

    return result


async def upsert_chunk(
    client: AsyncQdrantClient,
    *,
    chunk_id: UUID,
    document_id: UUID,
    case_id: UUID,
    chunk_index: int,
    text: str,
    vector: list[float] | tuple[float, ...],
    page_number: int | None = None,
    metadata: dict | None = None,
    model_name: str | None = None,
    model_version: str | None = None,
) -> None:
    """Insert or replace a chunk vector using its PostgreSQL chunk UUID."""
    if isinstance(chunk_index, bool) or not isinstance(chunk_index, int):
        raise ValueError("chunk_index must be an integer")
    if chunk_index < 0:
        raise ValueError("chunk_index cannot be negative")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text must not be empty")
    if page_number is not None and (
        isinstance(page_number, bool)
        or not isinstance(page_number, int)
        or page_number < 1
    ):
        raise ValueError("page_number must be a positive integer or None")
    if metadata is not None and not isinstance(metadata, dict):
        raise ValueError("metadata must be a dictionary or None")

    payload = {
        "chunk_id": str(chunk_id),
        "document_id": str(document_id),
        "case_id": str(case_id),
        "chunk_index": chunk_index,
        "page_number": page_number,
        "text": text,
        "metadata": metadata or {},
        "model_name": model_name,
        "model_version": model_version,
    }

    await client.upsert(
        collection_name=get_settings().qdrant_collection_name,
        points=[
            models.PointStruct(
                id=str(chunk_id),
                vector=_validate_vector(vector),
                payload=payload,
            )
        ],
        wait=True,
    )


async def delete_document_chunks(
    client: AsyncQdrantClient,
    document_id: UUID,
) -> None:
    """Delete all indexed vectors belonging to a document."""
    await client.delete(
        collection_name=get_settings().qdrant_collection_name,
        points_selector=models.FilterSelector(
            filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="document_id",
                        match=models.MatchValue(value=str(document_id)),
                    )
                ]
            )
        ),
        wait=True,
    )


async def search_chunks(
    client: AsyncQdrantClient,
    *,
    query_vector: list[float] | tuple[float, ...],
    limit: int = 10,
    case_id: UUID | None = None,
    document_id: UUID | None = None,
) -> list[models.ScoredPoint]:
    """Search for similar chunks, optionally scoped to a case or document."""
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive integer")

    conditions = []
    if case_id is not None:
        conditions.append(
            models.FieldCondition(
                key="case_id",
                match=models.MatchValue(value=str(case_id)),
            )
        )
    if document_id is not None:
        conditions.append(
            models.FieldCondition(
                key="document_id",
                match=models.MatchValue(value=str(document_id)),
            )
        )

    query_filter = models.Filter(must=conditions) if conditions else None

    response = await client.query_points(
        collection_name=get_settings().qdrant_collection_name,
        query=_validate_vector(query_vector),
        query_filter=query_filter,
        limit=limit,
        with_payload=True,
    )
    return response.points
