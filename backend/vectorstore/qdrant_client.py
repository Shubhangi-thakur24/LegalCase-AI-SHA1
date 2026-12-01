
import asyncio
import logging

from qdrant_client import AsyncQdrantClient, models
from qdrant_client.http.exceptions import UnexpectedResponse

from backend.core.config import get_settings

logger = logging.getLogger(__name__)

# Fields used for secure, filtered RAG retrieval.
KEYWORD_INDEX_FIELDS = (
    "chunk_id",
    "document_id",
    "case_id",
    "language",
    "document_type",
    "tenant_id",
    "workspace_id",
)


def create_qdrant_client() -> AsyncQdrantClient:
    """Create the shared asynchronous Qdrant client."""
    settings = get_settings()

    return AsyncQdrantClient(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key,
        timeout=10,
        check_compatibility=False,
    )


async def check_qdrant_connection(
    client: AsyncQdrantClient,
) -> bool:
    """Check whether Qdrant responds to a collection-list request."""
    try:
        await asyncio.wait_for(client.get_collections(), timeout=5.0)
        return True
    except Exception:
        logger.info("Qdrant is unavailable.", exc_info=True)
        return False


async def ensure_collection(
    client: AsyncQdrantClient,
    vector_size: int,
) -> None:
    """Create or validate the collection and prepare RAG filter indexes."""
    if (
        isinstance(vector_size, bool)
        or not isinstance(vector_size, int)
        or vector_size <= 0
    ):
        raise ValueError("vector_size must be a positive integer")

    settings = get_settings()
    collection_name = settings.qdrant_collection_name

    try:
        exists = await client.collection_exists(collection_name)

        if exists:
            info = await client.get_collection(collection_name)
            vectors = info.config.params.vectors

            if not isinstance(vectors, models.VectorParams):
                raise ValueError(
                    f"Collection '{collection_name}' must use "
                    "a single dense vector."
                )

            if vectors.size != vector_size:
                raise ValueError(
                    f"Collection '{collection_name}' has vector size "
                    f"{vectors.size}; expected {vector_size}. "
                    "Do not recreate it automatically."
                )
        else:
            await client.create_collection(
                collection_name=collection_name,
                vectors_config=models.VectorParams(
                    size=vector_size,
                    distance=models.Distance.COSINE,
                    on_disk=True,
                ),
                quantization_config=models.ScalarQuantization(
                    scalar=models.ScalarQuantizationConfig(
                        type=models.ScalarType.INT8,
                        quantile=0.99,
                        always_ram=True,
                    ),
                ),
                hnsw_config=models.HnswConfigDiff(
                    m=16,
                    ef_construct=128,
                    on_disk=False,
                ),
            )

        # Refresh the schema after collection creation.
        info = await client.get_collection(collection_name)
        payload_schema = info.payload_schema or {}

        for field_name in KEYWORD_INDEX_FIELDS:
            if field_name not in payload_schema:
                await client.create_payload_index(
                    collection_name=collection_name,
                    field_name=field_name,
                    field_schema=models.PayloadSchemaType.KEYWORD,
                    wait=True,
                )

        # Page numbers are numeric, so use an integer index.
        info = await client.get_collection(collection_name)
        payload_schema = info.payload_schema or {}

        if "page_number" not in payload_schema:
            await client.create_payload_index(
                collection_name=collection_name,
                field_name="page_number",
                field_schema=models.PayloadSchemaType.INTEGER,
                wait=True,
            )

    except UnexpectedResponse:
        logger.exception(
            "Qdrant collection setup failed for '%s'.",
            collection_name,
        )
        raise


async def close_qdrant_client(
    client: AsyncQdrantClient,
) -> None:
    """Close the shared asynchronous client."""
    await client.close()
