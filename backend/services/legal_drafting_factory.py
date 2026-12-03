from __future__ import annotations

import asyncio
import logging
from typing import Optional

from fastapi import Request

logger = logging.getLogger(__name__)
_init_lock = asyncio.Lock()


async def get_legal_drafting_agent(request: Request):
    app = request.app
    app_state = app.state

    service = getattr(app_state, "legal_drafting_agent", None)
    if service is not None:
        return service

    async with _init_lock:
        service = getattr(app_state, "legal_drafting_agent", None)
        if service is not None:
            return service

        return _create_legal_drafting_agent(app_state)


def _create_legal_drafting_agent(app_state):
    import os
    from backend.services.legal_drafting_agent import create_legal_drafting_agent
    from backend.rag.retrieval.hybrid_search import HybridSearch
    from backend.rag.retrieval.keyword_search import KeywordSearch
    from backend.rag.retrieval.retriever import Retriever
    from backend.services.ecourts_factory import get_ecourts_client

    qdrant_available = getattr(app_state, "qdrant_available", False)
    qdrant_client = getattr(app_state, "qdrant_client", None)

    embedding_service = getattr(app_state, "embedding_service", None)
    qdrant_store = getattr(app_state, "qdrant_store", None)
    semantic_search = None
    low_mem = os.getenv("LOW_MEMORY_MODE", "").strip().lower() in {"1", "true", "yes"}

    if qdrant_available and qdrant_client is not None and not low_mem:
        try:
            from backend.rag.retrieval.semantic_search import SemanticSearch
            from backend.rag.embeddings.embedding_service import EmbeddingService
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
            logger.warning("Could not initialize semantic search for legal drafting: %s", exc)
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
    
    ecourts_client = None
    try:
        ecourts_client = get_ecourts_client()
    except Exception as exc:
        logger.debug("eCourts client not available for legal drafting: %s", exc)
    
    from backend.rag.llm.llm_factory import LLMFactory
    llm = LLMFactory.create()
    
    service = create_legal_drafting_agent(
        llm=llm,
        ecourts_client=ecourts_client,
        retriever=retriever,
    )

    app_state.embedding_service = embedding_service
    app_state.qdrant_store = qdrant_store
    app_state.keyword_search = keyword_search
    app_state.legal_drafting_agent = service

    logger.info("Legal Drafting Agent initialized (semantic=%s, ecourts=%s).", 
                semantic_search is not None, ecourts_client is not None)
    return service
