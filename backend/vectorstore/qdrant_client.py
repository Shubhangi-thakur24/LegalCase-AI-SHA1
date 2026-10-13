
import logging

from qdrant_client import AsyncQdrantClient, models
from qdrant_client.http.exceptions import UnexpectedResponse

from backend.core.config import get_settings

logger = logging.getLogger(__name__)


def create_qdrant_client() -> AsyncQdrantClient:
    """Create an asynchronous Qdrant client from application settings."""
    settings = get_settings()
    return AsyncQdrantClient(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key,
        timeout=3,
    )

async def check_qdrant_connection(
    client: AsyncQdrantClient,
) -> bool:
    """Return whether Qdrant responds to a collection-list request."""
    try:
        await client.get_collections()
        return True
    except Exception:
        logger.info("Qdrant is unavailable.", exc_info=True)
        return False



async def ensure_collection(
    client: AsyncQdrantClient,
    vector_size: int,
) -> None:
    """Create or validate a collection and ensure its payload indexes exist."""
    if isinstance(vector_size, bool) or not isinstance(vector_size, int):
        raise ValueError("vector_size must be a positive integer")
    if vector_size <= 0:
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
                    f"Collection '{collection_name}' "
                    "does not use a single dense vector"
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
                ),
            )

        # Create the indexes required by filtered searches.
        info = await client.get_collection(collection_name)
        payload_schema = info.payload_schema or {}

        for field_name in ("document_id", "case_id"):
            if field_name not in payload_schema:
                await client.create_payload_index(
                    collection_name=collection_name,
                    field_name=field_name,
                    field_schema=models.PayloadSchemaType.KEYWORD,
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
    """Close the asynchronous client."""
    await client.close()
