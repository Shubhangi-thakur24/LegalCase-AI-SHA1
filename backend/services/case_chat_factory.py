
import logging

from fastapi import HTTPException, Request, status

logger = logging.getLogger(__name__)


def get_case_chat_service(request: Request):
    """Return the cached Case Chat service or initialize it once."""

    app = request.app
    app_state = app.state

    # Reuse the existing service and its shared dependencies.
    service = getattr(app_state, "case_chat_service", None)

    if service is not None:
        return service

    # Retrieval requires an available Qdrant connection.
    if not getattr(app_state, "qdrant_available", False):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Legal document retrieval is currently unavailable.",
        )

    qdrant_client = getattr(app_state, "qdrant_client", None)

    if qdrant_client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Legal document retrieval is not initialized.",
        )

    try:
        from backend.rag.embeddings.embedding_service import (
            EmbeddingService,
        )
        from backend.rag.retrieval.keyword_search import KeywordSearch
        from backend.rag.retrieval.semantic_search import SemanticSearch
        from backend.rag.retrieval.hybrid_search import HybridSearch
        from backend.rag.retrieval.retriever import Retriever
        from backend.services.case_chat import CaseChatService
        from backend.vectorstore.qdrant_store import QdrantStore

        # Initialize the embedding model and vector store.
        embedding_service = EmbeddingService()

        qdrant_store = QdrantStore(
            client=qdrant_client,
            vector_size=embedding_service.dimension,
        )

        # Build the retrieval pipeline.
        semantic_search = SemanticSearch(
            embedding_service=embedding_service,
            qdrant_store=qdrant_store,
        )

        keyword_search = KeywordSearch()

        hybrid_search = HybridSearch(
            semantic_search=semantic_search,
            keyword_search=keyword_search,
            semantic_weight=0.7,
            keyword_weight=0.3,
        )

        retriever = Retriever(
            hybrid_search=hybrid_search,
        )

        service = CaseChatService(
            retriever=retriever,
        )

        app_state.embedding_service = embedding_service
        app_state.qdrant_store = qdrant_store
        app_state.keyword_search = keyword_search
        app_state.case_chat_service = service

        logger.info("AI case-chat service initialized.")

        return service

    except HTTPException:
        raise

    except Exception as exc:
        logger.exception("Failed to initialize AI case-chat service.")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI case chat could not be initialized.",
        ) from exc
