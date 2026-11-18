"""Redis connection management for LegalCase AI."""

import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

from backend.core.config import get_settings

logger = logging.getLogger(__name__)


def create_redis_client() -> Redis:
    """Create an asynchronous Redis client from application settings."""
    settings = get_settings()

    return Redis.from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
        socket_connect_timeout=0.5,
        socket_timeout=1.0,
        health_check_interval=30,
    )


async def check_redis_connection(client: Redis) -> bool:
    """Return False when Redis is unavailable."""
    try:
        return bool(await client.ping())
    except RedisError as exc:
        logger.warning("Redis health check failed (%s: %s)", type(exc).__name__, exc)
        return False


async def close_redis_client(client: Redis) -> None:
    """Close the Redis client and its connections."""
    await client.aclose()


