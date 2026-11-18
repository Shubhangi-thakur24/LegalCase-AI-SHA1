
"""FastAPI application entry point for LegalCase AI."""

import asyncio
import logging
import warnings
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, cast

# Filter benign deprecation and unauthenticated HF hub rate-limit notices
warnings.filterwarnings("ignore", message=".*unauthenticated requests to the HF Hub.*")
warnings.filterwarnings("ignore", category=DeprecationWarning, module="starlette")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.exceptions import RedisError
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.types import ExceptionHandler

from backend.api.auth import router as auth_router
from backend.api.cases import router as cases_router
from backend.api.case_chat import router as case_chat_router
from backend.api.courtroom import router as courtroom_router
from backend.api.classification import router as classification_router
from backend.api.documents import router as documents_router, documents_root_router
from backend.api.ecourts import router as ecourts_router
from backend.api.health import router as health_router
from backend.api.qa import router as qa_router
from backend.api.legal_sources import router as legal_sources_router
from backend.api.important_facts import (
    router as important_facts_router,
)
from backend.api.knowledge_graph_build import router as kg_build_router
from backend.api.knowledge_graph_web import router as kg_web_router
from backend.api.legal_research import router as legal_research_router
from backend.api.ner import router as ner_router
from backend.api.precedents import router as precedents_router
from backend.api.similar_cases import router as similar_cases_router
from backend.api.web_research import router as web_research_router

from backend.core.config import get_settings
from backend.core.firebase_admin import initialize_firebase_admin
from backend.core.logging import configure_logging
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

from backend.knowledge_graph.router import (
    router as knowledge_graph_router,
)

settings = get_settings()
configure_logging(settings.log_level)

logger = logging.getLogger(__name__)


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
                
                async def _background_rag_prewarm(state: Any) -> None:
                    try:
                        from backend.services.case_chat_factory import _create_case_chat_service
                        await asyncio.to_thread(_create_case_chat_service, state)
                        logger.info("RAG and Case Chat pipeline pre-warmed in background.")
                    except Exception as rag_err:
                        logger.debug("Background RAG pre-warm deferred: %s", rag_err)

                asyncio.create_task(_background_rag_prewarm(app.state))
            else:
                logger.warning(
                    "Qdrant is unavailable. "
                    "Semantic retrieval cannot run until it is available."
                )

        except Exception:
            logger.exception("Qdrant initialization failed.")
            app.state.qdrant_available = False

        try:
            initialize_firebase_admin()
            logger.info("Firebase Admin SDK initialized.")
        except Exception:
            logger.exception("Firebase Admin SDK initialization failed.")

        try:
            from backend.database.resilience import ensure_database_running
            ensure_database_running()

            from backend.database.session import engine
            from sqlalchemy import text
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            logger.info("PostgreSQL database connection established.")
        except Exception as exc:
            logger.warning(
                "PostgreSQL database connection failed: %s. "
                "Ensure PostgreSQL is running on port 5432.",
                exc,
            )

        try:
            from backend.knowledge_graph.connection import verify_neo4j_connection
            kg_status = await verify_neo4j_connection()
            if kg_status.get("connected"):
                logger.info("Knowledge Graph: Neo4j cluster connected.")
            else:
                logger.info("Knowledge Graph status: %s", kg_status.get("reason", "Local in-memory graph active."))
        except Exception as kg_err:
            logger.info("Knowledge Graph status check deferred: %s", kg_err)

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

        try:
            from backend.knowledge_graph.connection import close_neo4j_driver
            await close_neo4j_driver()
            logger.info("Neo4j driver closed.")
        except Exception:
            logger.exception("Error while closing Neo4j driver.")

        try:
            from backend.database.session import engine
            await engine.dispose()
            logger.info("Database engine disposed.")
        except Exception:
            logger.exception("Error while disposing database engine.")


_is_production = settings.environment == "production"

app = FastAPI(
    title=settings.app_name,
    lifespan=lifespan,
    docs_url=None if _is_production else "/docs",
    redoc_url=None if _is_production else "/redoc",
    openapi_url=None if _is_production else "/openapi.json",
)

# Rate limiting.
app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    cast(ExceptionHandler, _rate_limit_exceeded_handler),
)

@app.exception_handler(ConnectionRefusedError)
async def handle_connection_refused(_request, _exc):
    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database connection refused. Please ensure PostgreSQL is running.",
            "error": "database_unavailable",
        },
    )

app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(health_router, prefix="/api/v1")
app.include_router(qa_router)
app.include_router(auth_router)
app.include_router(cases_router)
app.include_router(case_chat_router)
app.include_router(courtroom_router)
app.include_router(documents_router)
app.include_router(documents_root_router)
app.include_router(classification_router)
app.include_router(ner_router)
app.include_router(precedents_router)
app.include_router(similar_cases_router)
app.include_router(important_facts_router)
app.include_router(ecourts_router)
app.include_router(knowledge_graph_router)
app.include_router(legal_sources_router)
app.include_router(legal_research_router)
app.include_router(web_research_router)
app.include_router(kg_build_router)
app.include_router(kg_web_router)




