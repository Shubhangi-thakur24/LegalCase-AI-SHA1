
"""FastAPI application entry point for KanoonDrishti AI."""

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator, cast

from fastapi import FastAPI
from redis.exceptions import RedisError
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.types import ExceptionHandler

from backend.api.auth import router as auth_router
from backend.api.cases import router as cases_router
from backend.api.case_chat import router as case_chat_router
from backend.api.classification import router as classification_router
from backend.api.documents import router as documents_router
from backend.api.ecourts import router as ecourts_router
from backend.api.health import router as health_router
from backend.api.legal_sources import router as legal_sources_router
from backend.api.ner import router as ner_router
from backend.api.precedents import router as precedents_router
from backend.api.similar_cases import router as similar_cases_router
from backend.api.important_facts import (
    router as important_facts_router,
)

from backend.core.config import get_settings
from backend.core.rate_limit import limiter
from backend.core.redis_client import (
    check_redis_connection,
    close_redis_client,
    create_redis_client,
)
from backend.vectorstore.qdrant_client import (
    check_qdrant_connection,
    close_qdrant_client,
    create_qdrant_client,
)
from backend.vectorstore.qdrant_store import QdrantStore

from backend.knowledge_graph.router import (
    router as knowledge_graph_router,
)

logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage shared Redis and Qdrant clients during app lifecycle."""

    redis_client = None
    qdrant_client = None

    app.state.redis_client = None
    app.state.redis_available = False
    app.state.qdrant_client = None
    app.state.qdrant_available = False
    app.state.qdrant_store = None
    app.state.case_chat_service = None
    app.state.legal_research_service = None
    app.state.ecourts_client = None

    try:
        try:
            redis_client = create_redis_client()
            app.state.redis_client = redis_client

            app.state.redis_available = await check_redis_connection(
                redis_client
            )

            if app.state.redis_available:
                logger.info("Redis connection established.")
            else:
                logger.warning(
                    "Redis is unavailable. "
                    "Redis-dependent features may be unavailable."
                )

        except RedisError:
            logger.exception("Redis connection check failed.")
            app.state.redis_available = False

        try:
            qdrant_client = create_qdrant_client()
            app.state.qdrant_client = qdrant_client

            app.state.qdrant_available = await check_qdrant_connection(
                qdrant_client
            )

            if app.state.qdrant_available:
                logger.info("Qdrant connection established.")
            else:
                logger.warning(
                    "Qdrant is unavailable. "
                    "Semantic retrieval cannot run until it is available."
                )

        except Exception:
            logger.exception("Qdrant initialization failed.")
            app.state.qdrant_available = False

        yield

    finally:
        if qdrant_client is not None:
            try:
                await close_qdrant_client(qdrant_client)
                logger.info("Qdrant client closed.")
            except Exception:
                logger.exception("Error while closing Qdrant client.")

        if redis_client is not None:
            try:
                await close_redis_client(redis_client)
                logger.info("Redis client closed.")
            except Exception:
                logger.exception("Error while closing Redis client.")


app = FastAPI(
    title=settings.app_name,
    lifespan=lifespan,
)

# Rate limiting.
app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    cast(ExceptionHandler, _rate_limit_exceeded_handler),
)

app.add_middleware(SlowAPIMiddleware)



def get_case_chat_service():
    """Lazily create the case-chat pipeline using shared infrastructure."""

    service = getattr(app.state, "case_chat_service", None)
    if service is not None:
        return service

    if not getattr(app.state, "qdrant_available", False):
        raise RuntimeError("Qdrant is unavailable.")

    qdrant_client = getattr(app.state, "qdrant_client", None)
    if qdrant_client is None:
        raise RuntimeError("The shared Qdrant client is not initialized.")

    from backend.rag.embeddings.embedding_service import EmbeddingService
    from backend.rag.retrieval.keyword_search import KeywordSearch
    from backend.rag.retrieval.semantic_search import SemanticSearch
    from backend.rag.retrieval.hybrid_search import HybridSearch
    from backend.rag.retrieval.retriever import Retriever
    from backend.services.case_chat import CaseChatService
    from backend.vectorstore.qdrant_store import QdrantStore

    embedding_service = EmbeddingService()

    qdrant_store = QdrantStore(
        client=qdrant_client,
        vector_size=embedding_service.dimension,
    )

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

    retriever = Retriever(hybrid_search=hybrid_search)
    service = CaseChatService(retriever=retriever)

    app.state.qdrant_store = qdrant_store
    app.state.embedding_service = embedding_service
    app.state.keyword_search = keyword_search
    app.state.case_chat_service = service

    logger.info("Case-chat service initialized.")
    return service

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(cases_router)
app.include_router(case_chat_router)
app.include_router(documents_router)
app.include_router(classification_router)
app.include_router(ner_router)
app.include_router(precedents_router)
app.include_router(similar_cases_router)
app.include_router(important_facts_router)
app.include_router(ecourts_router)
app.include_router(knowledge_graph_router)
app.include_router(legal_sources_router)