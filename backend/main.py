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
from backend.api.admin import router as admin_router
from backend.api.legal_news import router as legal_news_router, scheduled_refresh as scheduled_legal_news_refresh
from backend.api.cases import router as cases_router
from backend.api.case_ai_services import router as case_ai_services_router
from backend.api.case_chat import router as case_chat_router
from backend.api.chat_stream import router as chat_stream_router
from backend.api.knowledge_chat import router as knowledge_chat_router
from backend.api.courtroom import router as courtroom_router
from backend.api.courtroom_voice import router as courtroom_voice_router
from backend.api.classification import router as classification_router
from backend.api.documents import router as documents_router, documents_root_router
from backend.api.ecourts import router as ecourts_router
from backend.api.health import router as health_router, health_root_router
from backend.api.qa import router as qa_router, legacy_router as qa_legacy_router
from backend.api.legal_sources import router as legal_sources_router
from backend.api.important_facts import (
    router as important_facts_router,
)
from backend.api.knowledge_graph_build import router as kg_build_router
from backend.api.knowledge_graph_web import router as kg_web_router
from backend.api.legal_research import router as legal_research_router
from backend.api.legal_editor import router as legal_editor_router, workspace_router as legal_editor_workspace_router
from backend.api.ner import router as ner_router
from backend.api.precedents import router as precedents_router
from backend.api.similar_cases import router as similar_cases_router
from backend.api.web_research import (
    legal_research_stream_router,
    router as web_research_router,
    standalone_research_router,
)
from backend.api.history import router as history_router
from backend.api.knowledge_graph import router as kg_cases_router
from backend.api.scholarly import router as scholarly_router
from backend.api.personal_library import router as personal_library_router
from backend.api.library_documents import router as library_documents_router
from backend.api.library_content import router as library_content_router
from backend.api.library_research import router as library_research_router

from backend.core.config import get_settings
from backend.core.exception_handlers import register_exception_handlers
from backend.core.firebase_admin import initialize_firebase_admin
from backend.core.logging import configure_logging
from backend.core.middleware import (
    AuthenticationMiddleware,
    APIMetricsMiddleware,
    RequestIDMiddleware,
    StructuredLoggingMiddleware,
)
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
from backend.api.library_media import router as library_media_router
from backend.api.health_ready import router as health_ready_router
from backend.core.production_guard import apply_production_hardening, is_production_env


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
    app.state.rag_index_ready = False
    app.state.rag_index_error = None
    app.state.rag_bootstrap_status = "initializing"
    app.state.knowledge_graph_schema_ready = False
    app.state.case_chat_service = None
    app.state.legal_research_service = None
    app.state.ecourts_client = None

    import os
    if settings.environment == "testing" or os.getenv("ENVIRONMENT") == "testing":
        logger.info("Testing environment active: skipping external network service discovery.")
        yield
        return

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
            for _attempt in range(6):
                if app.state.qdrant_available:
                    break
                await asyncio.sleep(2)
                app.state.qdrant_available = await check_qdrant_connection(qdrant_client)

            low_mem = os.getenv("LOW_MEMORY_MODE", "").strip().lower() in {"1", "true", "yes"}
            if app.state.qdrant_available:
                logger.info("Qdrant connection established.")

            async def _background_rag_prewarm(state: Any) -> None:
                try:
                    for _attempt in range(30):
                        if await check_qdrant_connection(qdrant_client):
                            state.qdrant_available = True
                            break
                        state.rag_bootstrap_status = "initializing"
                        await asyncio.sleep(5)
                    if not state.qdrant_available:
                        raise RuntimeError("Qdrant did not become available during startup.")
                    await asyncio.sleep(2)
                    from backend.services.case_chat_factory import prewarm_case_chat_service
                    await prewarm_case_chat_service(state)
                    state.rag_bootstrap_status = "ready"
                    logger.info("RAG and Case Chat pipeline pre-warmed in background.")
                except Exception as rag_err:
                    state.rag_bootstrap_status = "unavailable"
                    state.rag_index_error = type(rag_err).__name__
                    logger.warning("Background RAG activation failed: %s", type(rag_err).__name__)

            if low_mem:
                app.state.rag_bootstrap_status = "unavailable"
                app.state.rag_index_error = "LOW_MEMORY_MODE"
                logger.info("Qdrant connection established (LOW_MEMORY_MODE active: skipping local PyTorch prewarm).")
            else:
                app.state.rag_bootstrap_status = "initializing"
                if not app.state.qdrant_available:
                    logger.warning("Qdrant is unavailable. Background RAG activation will retry.")
                asyncio.create_task(_background_rag_prewarm(app.state))

        except Exception:
            logger.exception("Qdrant initialization failed.")
            app.state.qdrant_available = False
            app.state.rag_bootstrap_status = "unavailable"

        try:
            initialize_firebase_admin()
            logger.info("Firebase Admin SDK initialized.")
        except Exception:
            logger.exception("Firebase Admin SDK initialization failed.")

        try:
            from urllib.parse import urlparse
            from backend.core.config import get_settings
            from backend.database.resilience import check_postgres_socket, ensure_database_running

            db_settings = get_settings()
            db_parsed = urlparse(db_settings.database_url)
            db_host = db_parsed.hostname or "127.0.0.1"
            db_port = db_parsed.port or 5432

            db_running = ensure_database_running(host=db_host, port=db_port)
            if db_running or check_postgres_socket(host=db_host, port=db_port):
                from backend.database.session import engine
                from sqlalchemy import text
                async with engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
                logger.info("PostgreSQL database connection established.")

                # Ensure database schema is migrated to head before running seeders or queries.
                if getattr(settings, "run_migrations", True):
                    try:
                        from backend.database.migration_runner import run_database_migrations
                        await asyncio.to_thread(run_database_migrations)
                        logger.info("Database migrations verified and up to date.")
                    except Exception as mig_err:
                        logger.warning("Database migration verification deferred: %s", mig_err)
                        if settings.environment == "production" and settings.run_migrations:
                            raise

                # Seed the super-admin account (idempotent).
                try:
                    from backend.core.super_admin_seeder import seed_super_admin
                    from backend.database.session import SessionLocal
                    async with SessionLocal() as seed_session:
                        await seed_super_admin(seed_session)
                except Exception as seed_err:
                    logger.warning("Super-admin seeder deferred: %s", seed_err)
            else:
                logger.warning("PostgreSQL is not reachable on %s:%s.", db_host, db_port)
        except Exception as exc:
            if settings.environment == "production" and settings.run_migrations:
                raise
            logger.warning(
                "PostgreSQL database connection failed: %s. "
                "Ensure PostgreSQL is reachable at configured host/port.",
                exc,
            )

        try:
            from backend.knowledge_graph.connection import verify_neo4j_connection
            kg_status = await verify_neo4j_connection()
            if kg_status.get("connected"):
                from backend.knowledge_graph.services import KnowledgeGraphService
                await KnowledgeGraphService().initialize_schema()
                app.state.knowledge_graph_schema_ready = True
                logger.info("Knowledge Graph: Neo4j cluster connected.")
            else:
                logger.info("Knowledge Graph status: %s", kg_status.get("reason", "Local in-memory graph active."))
        except Exception as kg_err:
            app.state.knowledge_graph_schema_ready = False
            logger.info("Knowledge Graph status check deferred: %s", kg_err)

        logger.info("LegalCase AI application startup complete.")
        if settings.legal_news_scheduler_enabled:
            legal_news_task = asyncio.create_task(scheduled_legal_news_refresh())
        from backend.services.alert_remediation import scheduled_alert_remediation
        remediation_task = asyncio.create_task(scheduled_alert_remediation(app))
        yield

    finally:
        if "remediation_task" in locals():
            remediation_task.cancel()
            try:
                await remediation_task
            except asyncio.CancelledError:
                pass
        if "legal_news_task" in locals():
            legal_news_task.cancel()
            try:
                await legal_news_task
            except asyncio.CancelledError:
                pass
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
            from backend.core.auth_tokens import close_token_store
            await close_token_store()
        except Exception:
            pass

        try:
            from backend.knowledge_graph.connection import close_neo4j_driver
            await close_neo4j_driver()
            logger.info("Neo4j driver closed.")
        except Exception:
            logger.exception("Error while closing Neo4j driver.")

        try:
            from backend.core.middleware import flush_pending_metrics
            await flush_pending_metrics()
        except Exception:
            pass

        try:
            from backend.database.session import engine
            await engine.dispose()
            logger.info("Database engine disposed.")
        except Exception:
            logger.exception("Error while disposing database engine.")

        # Cleanup courtroom voice sessions
        try:
            from backend.api.courtroom_voice import cleanup_voice_sessions
            await cleanup_voice_sessions()
            logger.info("Courtroom voice sessions cleaned up.")
        except Exception:
            logger.exception("Error while cleaning up voice sessions.")


_is_production = settings.environment == "production"

app = FastAPI(
    telemetry={"tracing": False, "metrics": False, "logs": False},
    title=settings.app_name,
    description="LegalCase AI: Explainable Bilingual Multi-Agent Legal Intelligence Platform",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None if _is_production else "/docs",
    redoc_url=None if _is_production else "/redoc",
    openapi_url=None if _is_production else "/openapi.json",
)

# Rate limiting.
app.state.limiter = limiter

# Centralized exception handlers for consistent, secure error envelopes
register_exception_handlers(app)
app.add_exception_handler(
    RateLimitExceeded,
    cast(ExceptionHandler, _rate_limit_exceeded_handler),
)

# Middleware stack (executed in reverse order: RequestID -> Logging -> Auth -> SlowAPI -> CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(AuthenticationMiddleware)
app.add_middleware(APIMetricsMiddleware)
app.add_middleware(StructuredLoggingMiddleware)
app.add_middleware(RequestIDMiddleware)

# Health and readiness probes
app.include_router(health_router)
app.include_router(health_router, prefix="/api/v1")
app.include_router(health_root_router)

# QA verification endpoints: v1 (/api/v1/qa) + legacy (/api/qa)
app.include_router(qa_router)
app.include_router(qa_legacy_router)

# Activity & audit history (both /api/v1/history and /history)
app.include_router(history_router, prefix="/api/v1")
app.include_router(history_router, prefix="")

# Core domain routers
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(legal_news_router)
app.include_router(cases_router)
app.include_router(case_ai_services_router)
app.include_router(case_chat_router)
app.include_router(chat_stream_router)
app.include_router(knowledge_chat_router)
app.include_router(legal_editor_router)
app.include_router(legal_editor_workspace_router)
app.include_router(courtroom_router)
app.include_router(courtroom_voice_router)
app.include_router(documents_router)
app.include_router(documents_root_router)
app.include_router(classification_router)
app.include_router(ner_router)
app.include_router(precedents_router)
app.include_router(similar_cases_router)
app.include_router(important_facts_router)
app.include_router(ecourts_router)
app.include_router(knowledge_graph_router)
app.include_router(kg_cases_router)
app.include_router(legal_sources_router)
app.include_router(legal_research_router)
app.include_router(web_research_router)
app.include_router(standalone_research_router)
app.include_router(legal_research_stream_router)
app.include_router(scholarly_router)
app.include_router(kg_build_router)
app.include_router(kg_web_router)
app.include_router(personal_library_router)
app.include_router(library_documents_router)
app.include_router(library_content_router)
app.include_router(library_research_router)
app.include_router(library_media_router)

apply_production_hardening(app)
app.include_router(health_ready_router)
