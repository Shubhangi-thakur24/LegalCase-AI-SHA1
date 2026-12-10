"""Factory for the shared agentic case chat service."""

import asyncio
import logging
import os
from typing import Optional

from fastapi import Request

logger = logging.getLogger(__name__)
_init_lock = asyncio.Lock()


async def get_case_chat_service(request: Request):
    return await _get_or_create_case_chat_service(request.app.state)


async def prewarm_case_chat_service(app_state):
    return await _get_or_create_case_chat_service(app_state)


async def get_fallback_case_chat_service(app_state):
    """Return a lexical/DB/LLM case-chat service when Qdrant or vector RAG is unavailable."""
    service = getattr(app_state, "fallback_case_chat_service", None)
    if service is not None:
        return service
    async with _init_lock:
        service = getattr(app_state, "fallback_case_chat_service", None)
        if service is not None:
            return service
        service = await asyncio.to_thread(_create_case_chat_service, app_state)
        app_state.fallback_case_chat_service = service
        return service


async def _get_or_create_case_chat_service(app_state):
    service = getattr(app_state, "case_chat_service", None)
    if service is not None:
        return service

    async with _init_lock:
        service = getattr(app_state, "case_chat_service", None)
        if service is not None:
            return service

        if getattr(app_state, "qdrant_available", True) is False:
            raise RuntimeError("Qdrant is unavailable; case RAG is not active yet.")

        service = await asyncio.to_thread(_create_case_chat_service, app_state)
        qdrant_store = getattr(app_state, "qdrant_store", None)
        if qdrant_store is None:
            app_state.rag_index_ready = False
            app_state.rag_index_error = "VECTOR_STORE_UNAVAILABLE"
            app_state.rag_bootstrap_status = "unavailable"
            raise RuntimeError("The embedding model or Qdrant vector store is unavailable.")
        try:
            await qdrant_store.initialize()
            app_state.rag_index_ready = True
            app_state.rag_index_error = None
            app_state.rag_bootstrap_status = "ready"
        except Exception as exc:
            app_state.rag_index_ready = False
            app_state.rag_index_error = type(exc).__name__
            app_state.rag_bootstrap_status = "unavailable"
            logger.exception("RAG vector collection initialization failed.")
            raise
        app_state.case_chat_service = service
        return service


def _create_case_chat_service(app_state):
    from backend.rag.retrieval.keyword_search import KeywordSearch
    from backend.rag.retrieval.hybrid_search import HybridSearch
    from backend.rag.retrieval.retriever import Retriever
    from backend.rag.agentic.agentic_case_chat import AgenticCaseChatService
    from backend.rag.agentic.tool_router import ToolRouter
    from backend.legal_research.graph_retriever import GraphRetriever
    from backend.services.ecourts_factory import get_ecourts_client

    qdrant_available = getattr(app_state, "qdrant_available", False)
    qdrant_client = getattr(app_state, "qdrant_client", None)

    embedding_service = getattr(app_state, "embedding_service", None)
    qdrant_store = getattr(app_state, "qdrant_store", None)
    semantic_search = None

    low_mem = os.getenv("LOW_MEMORY_MODE", "").strip().lower() in {"1", "true", "yes"}
    if qdrant_available and qdrant_client is not None and not low_mem:
        try:
            from backend.rag.embeddings.embedding_service import EmbeddingService
            from backend.rag.retrieval.semantic_search import SemanticSearch
            from backend.vectorstore.qdrant_store import QdrantStore

            if embedding_service is None:
                embedding_service = EmbeddingService()
            if qdrant_store is None:
                qdrant_store = QdrantStore(
                    client=qdrant_client,
                    vector_size=embedding_service.dimension,
                )
            semantic_search = SemanticSearch(
                embedding_service=embedding_service,
                qdrant_store=qdrant_store,
            )
        except Exception as exc:
            logger.warning("Could not initialize semantic search; falling back to lexical search: %s", exc)
            semantic_search = None

    keyword_search = getattr(app_state, "keyword_search", None)
    if keyword_search is None:
        keyword_search = KeywordSearch()

    hybrid_search = HybridSearch(
        semantic_search=semantic_search,
        keyword_search=keyword_search,
        semantic_weight=0.7 if semantic_search is not None else 0.0,
        keyword_weight=0.3 if semantic_search is not None else 1.0,
    )

    retriever = Retriever(hybrid_search=hybrid_search)
    
    # Initialize tool router with eCourts client
    ecourts_client = None
    try:
        ecourts_client = get_ecourts_client()
    except Exception as exc:
        logger.debug("eCourts client not available: %s", exc)
    
    tool_router = ToolRouter(
        retriever=retriever,
        graph_retriever=GraphRetriever(),
        ecourts_client=ecourts_client,
    )
    service = AgenticCaseChatService(retriever=retriever, tool_router=tool_router)

    app_state.embedding_service = embedding_service
    app_state.qdrant_store = qdrant_store
    app_state.keyword_search = keyword_search
    logger.info("AI agentic case-chat service initialized (semantic=%s, ecourts=%s).", 
                semantic_search is not None, ecourts_client is not None)
    return service
