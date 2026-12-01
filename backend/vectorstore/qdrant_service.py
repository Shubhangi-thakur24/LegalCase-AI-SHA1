
"""Vector indexing and filtered similarity search for legal chunks."""

import math
from uuid import UUID

from qdrant_client import AsyncQdrantClient, models

from backend.core.config import get_settings


def _validate_vector(
    vector: list[float] | tuple[float, ...],
) -> list[float]:
    """Validate a dense embedding vector."""
    if not isinstance(vector, (list, tuple)) or not vector:
        raise ValueError("vector must be a non-empty list or tuple")

    result: list[float] = []

    for index, value in enumerate(vector):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"vector[{index}] must be numeric")

        if not math.isfinite(value):
            raise ValueError(f"vector[{index}] must be finite")

        result.append(float(value))

    return result


def _optional_string(
    metadata: dict,
    field: str,
) -> str | None:
    """Convert an optional metadata identifier to a string."""
    value = metadata.get(field)

    if value is None:
        return None

    return str(value)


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
    """Insert or replace a chunk vector using its PostgreSQL UUID."""
    if (
        isinstance(chunk_index, bool)
        or not isinstance(chunk_index, int)
        or chunk_index < 0
    ):
        raise ValueError("chunk_index must be a non-negative integer")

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

    metadata = metadata or {}

    payload = {
        "chunk_id": str(chunk_id),
        "document_id": str(document_id),
        "case_id": str(case_id),
        "chunk_index": chunk_index,
        "page_number": page_number,
        "text": text,
        "metadata": metadata,
        "model_name": model_name,
        "model_version": model_version,
        # Top-level fields support efficient Qdrant filtering.
        "language": _optional_string(metadata, "language"),
        "document_type": _optional_string(metadata, "document_type"),
        "tenant_id": _optional_string(metadata, "tenant_id"),
        "workspace_id": _optional_string(metadata, "workspace_id"),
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


async def upsert_chunks_batch(
    client: AsyncQdrantClient,
    items: list[dict],
    *,
    batch_size: int = 64,
) -> None:
    """Batch-upsert embedded chunk payloads in bounded HTTP roundtrips."""
    collection_name = get_settings().qdrant_collection_name
    points: list[models.PointStruct] = []
    for item in items:
        text = str(item.get("text") or "")
        if not text.strip():
            continue
        meta = item.get("metadata") or {}
        points.append(
            models.PointStruct(
                id=str(item["chunk_id"]),
                vector=_validate_vector(item["vector"]),
                payload={
                    "chunk_id": str(item["chunk_id"]),
                    "document_id": str(item["document_id"]),
                    "case_id": str(item["case_id"]),
                    "chunk_index": int(item["chunk_index"]),
                    "page_number": item.get("page_number"),
                    "text": text,
                    "metadata": meta,
                    "model_name": item.get("model_name"),
                    "model_version": item.get("model_version"),
                    "language": _optional_string(meta, "language"),
                    "document_type": _optional_string(meta, "document_type"),
                    "tenant_id": _optional_string(meta, "tenant_id"),
                    "workspace_id": _optional_string(meta, "workspace_id"),
                },
            )
        )
    for start in range(0, len(points), batch_size):
        await client.upsert(
            collection_name=collection_name,
            points=points[start : start + batch_size],
            wait=True,
        )


async def delete_document_chunks(
    client: AsyncQdrantClient,
    document_id: UUID,
    case_id: UUID | str | None = None,
) -> None:
    """Delete every indexed chunk belonging to a document."""
    must_conditions: list[models.Condition] = [
        models.FieldCondition(
            key="document_id",
            match=models.MatchValue(value=str(document_id)),
        )
    ]
    if case_id is not None and str(case_id).strip():
        must_conditions.append(
            models.FieldCondition(
                key="case_id",
                match=models.MatchValue(value=str(case_id).strip()),
            )
        )

    await client.delete(
        collection_name=get_settings().qdrant_collection_name,
        points_selector=models.FilterSelector(
            filter=models.Filter(must=must_conditions)
        ),
        wait=True,
    )


async def delete_case_chunks(
    client: AsyncQdrantClient,
    case_id: UUID | str,
) -> None:
    """Delete every indexed chunk belonging to a case to prevent stale indexes."""
    normalized_case_id = str(case_id).strip()
    if not normalized_case_id:
        return

    await client.delete(
        collection_name=get_settings().qdrant_collection_name,
        points_selector=models.FilterSelector(
            filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="case_id",
                        match=models.MatchValue(value=normalized_case_id),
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
    case_id: UUID | str | None = None,
    document_id: UUID | str | None = None,
    allowed_document_ids: list[UUID | str] | None = None,
    page_number: int | None = None,
    language: str | None = None,
    document_type: str | None = None,
    tenant_id: UUID | str | None = None,
    workspace_id: UUID | str | None = None,
) -> list[models.ScoredPoint]:
    """Perform filtered semantic search over indexed legal chunks."""
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive integer")

    has_scope = any(
        bool(str(val).strip())
        for val in (case_id, document_id, tenant_id)
        if val is not None
    ) or bool(allowed_document_ids)

    if not has_scope:
        raise ValueError(
            "Search must be scoped to at least one non-empty case_id, "
            "document_id, allowed_document_ids, or tenant_id."
        )

    if allowed_document_ids is not None and not allowed_document_ids:
        # An explicitly empty allowlist must never become unrestricted search.
        return []

    if page_number is not None and (
        isinstance(page_number, bool)
        or not isinstance(page_number, int)
        or page_number < 1
    ):
        raise ValueError("page_number must be a positive integer or None")

    conditions: list[models.Condition] = []

    exact_filters = {
        "case_id": case_id,
        "document_id": document_id,
        "page_number": page_number,
        "language": language,
        "document_type": document_type,
        "tenant_id": tenant_id,
        "workspace_id": workspace_id,
    }

    for field_name, value in exact_filters.items():
        if value is not None:
            if isinstance(value, str) and not value.strip():
                continue
            conditions.append(
                models.FieldCondition(
                    key=field_name,
                    match=models.MatchValue(value=str(value).strip() if isinstance(value, str) else str(value)),
                )
                if field_name != "page_number"
                else models.FieldCondition(
                    key=field_name,
                    match=models.MatchValue(value=value),
                )
            )

    if allowed_document_ids is not None:
        conditions.append(
            models.FieldCondition(
                key="document_id",
                match=models.MatchAny(
                    any=[str(doc_id) for doc_id in allowed_document_ids]
                ),
            )
        )

    query_filter = (
        models.Filter(must=conditions)
        if conditions
        else None
    )

    response = await client.query_points(
        collection_name=get_settings().qdrant_collection_name,
        query=_validate_vector(query_vector),
        query_filter=query_filter,
        limit=limit,
        with_payload=True,
        with_vectors=False,
    )

    return response.points
