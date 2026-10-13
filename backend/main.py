from typing import AsyncIterator, cast

from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.types import ExceptionHandler

from backend.api.auth import router as auth_router
from backend.api.cases import router as cases_router
from backend.api.classification import router as classification_router
from backend.api.documents import router as documents_router
from backend.api.health import router as health_router
from backend.core.config import get_settings
from backend.core.rate_limit import limiter
from backend.api.ner import router as ner_router
from backend.api.precedents import router as precedents_router

import logging
from contextlib import asynccontextmanager

from redis.exceptions import RedisError

from backend.core.redis_client import (
    check_redis_connection,
    close_redis_client,
    create_redis_client,
)
settings = get_settings()

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage Redis connection lifecycle without blocking app startup."""
    redis_client = create_redis_client()
    app.state.redis_client = redis_client

    try:
        app.state.redis_available = await check_redis_connection(
            redis_client
        )

        if app.state.redis_available:
            logger.info("Redis connection established")
        else:
            logger.warning(
                "Redis is unavailable; continuing without Redis-dependent features"
            )

        yield

    finally:
        await close_redis_client(redis_client)
        logger.info("Redis client closed")


app = FastAPI(
    title=settings.app_name,
    lifespan=lifespan,
    security=[
        {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
        }
    ],
)

app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    cast(ExceptionHandler, _rate_limit_exceeded_handler),
)

app.add_middleware(SlowAPIMiddleware)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(cases_router)
app.include_router(documents_router)
app.include_router(classification_router)
app.include_router(ner_router)
app.include_router(precedents_router)