"""Redis connection management for LegalCase AI."""

from __future__ import annotations

import asyncio
import logging
import socket
from urllib.parse import urlparse

from redis.asyncio import Redis

from backend.core.config import get_settings

logger = logging.getLogger(__name__)


def is_redis_socket_open(host: str | None = None, port: int | None = None) -> bool:
    """Quick synchronous check if the configured Redis TCP port is reachable."""
    if host is None or port is None:
        parsed = urlparse(get_settings().redis_url)
        host = host or parsed.hostname or "localhost"
        port = port or parsed.port or 6379

    try:
        with socket.create_connection((host, port), timeout=1.5):
            return True
    except Exception:
        return False


def create_redis_client() -> Redis:
    """Create an asynchronous Redis client from application settings."""
    settings = get_settings()
    redis_url = (settings.redis_url or "").strip()

    if "<" in redis_url or ">" in redis_url:
        raise ValueError(
            f"REDIS_URL contains unreplaced template placeholders ({redis_url!r}). "
            "Replace <PASSWORD>/<HOST>/<PORT> with your actual Redis credentials in backend/.env."
        )

    kwargs: dict = {
        "encoding": "utf-8",
        "decode_responses": True,
        "socket_connect_timeout": 5.0,
        "socket_timeout": 5.0,
        "health_check_interval": 30,
        "retry_on_timeout": True,
    }
    if redis_url.startswith("rediss://"):
        kwargs["ssl_cert_reqs"] = "none"

    return Redis.from_url(redis_url, **kwargs)


async def check_redis_connection(client: Redis) -> bool:
    """Return False when Redis is unavailable; never raise."""
    try:
        return bool(await asyncio.wait_for(client.ping(), timeout=5.0))
    except Exception as exc:
        logger.warning("Redis health check failed (%s: %s)", type(exc).__name__, exc)
        return False


async def close_redis_client(client: Redis) -> None:
    """Close the Redis client and its connections."""
    await client.aclose()
