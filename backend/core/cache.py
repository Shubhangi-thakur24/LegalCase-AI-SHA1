"""Multi-layer asynchronous Redis caching service for LegalCase AI.

Provides high-throughput distributed caching for user authentication, case permissions,
and query results with in-memory degradation when Redis is offline.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Awaitable, Callable
from uuid import UUID

from backend.core.config import get_settings
from backend.core.redis_client import create_redis_client

logger = logging.getLogger(__name__)


class CacheService:
    """Async Redis cache with local in-memory fallback and TTL management."""

    def __init__(self) -> None:
        self._redis = None
        self._redis_available: bool = False
        self._last_check: float = 0.0
        self._memory_cache: dict[str, tuple[Any, float]] = {}
        self._lock: asyncio.Lock | None = None

    @property
    def lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    async def _get_redis(self):
        now = time.time()
        if not self._redis_available and (now - self._last_check < 30.0):
            return None
        self._last_check = now
        from backend.core.redis_client import is_redis_socket_open
        if not is_redis_socket_open():
            self._redis_available = False
            return None
        if self._redis is None:
            try:
                self._redis = create_redis_client()
                self._redis_available = True
            except Exception:
                self._redis_available = False
                return None
        return self._redis

    async def get(self, key: str) -> Any:
        """Retrieve a value by key from Redis or in-memory fallback."""
        settings = get_settings()
        if not getattr(settings, "cache_enabled", True):
            return None

        redis = await self._get_redis()
        if redis is not None:
            try:
                raw = await asyncio.wait_for(redis.get(key), timeout=0.3)
                if raw is not None:
                    return json.loads(raw)
            except Exception as exc:
                logger.debug("Redis cache get error for %s (%s)", key, exc)

        # Fallback to in-memory cache
        async with self.lock:
            entry = self._memory_cache.get(key)
            if entry is not None:
                val, expires_at = entry
                if expires_at > time.time():
                    return val
                del self._memory_cache[key]
        return None

    async def set(
        self,
        key: str,
        value: Any,
        ttl_seconds: int | None = None,
    ) -> bool:
        """Store a JSON-serializable value with TTL."""
        settings = get_settings()
        if not getattr(settings, "cache_enabled", True):
            return False

        ttl = ttl_seconds if ttl_seconds is not None else getattr(settings, "cache_default_ttl_seconds", 300)
        serialized = json.dumps(value, default=str)

        redis = await self._get_redis()
        redis_ok = False
        if redis is not None:
            try:
                await asyncio.wait_for(redis.set(key, serialized, ex=ttl), timeout=0.3)
                redis_ok = True
            except Exception as exc:
                logger.debug("Redis cache set error for %s (%s)", key, exc)

        # Always maintain in-memory entry for fast local hits / fallback
        async with self.lock:
            # Clean up old entries if memory cache exceeds 5000 items
            if len(self._memory_cache) > 5000:
                now = time.time()
                self._memory_cache = {
                    k: v for k, v in self._memory_cache.items() if v[1] > now
                }
            self._memory_cache[key] = (value, time.time() + ttl)

        return redis_ok or True

    async def delete(self, key: str) -> bool:
        """Delete a key from all cache tiers."""
        redis = await self._get_redis()
        if redis is not None:
            try:
                await asyncio.wait_for(redis.delete(key), timeout=0.3)
            except Exception as exc:
                logger.debug("Redis cache delete error for %s (%s)", key, exc)

        async with self.lock:
            self._memory_cache.pop(key, None)
        return True

    async def delete_pattern(self, pattern: str) -> int:
        """Invalidate keys matching wildcard pattern."""
        deleted = 0
        redis = await self._get_redis()
        if redis is not None:
            try:
                cursor = 0
                while True:
                    cursor, keys = await redis.scan(cursor=cursor, match=pattern, count=100)
                    if keys:
                        await redis.delete(*keys)
                        deleted += len(keys)
                    if cursor == 0:
                        break
            except Exception as exc:
                logger.debug("Redis cache delete_pattern error for %s (%s)", pattern, exc)

        # Invalidate in-memory matching prefix
        prefix = pattern.rstrip("*")
        async with self.lock:
            keys_to_del = [k for k in self._memory_cache if k.startswith(prefix)]
            for k in keys_to_del:
                self._memory_cache.pop(k, None)
            deleted += len(keys_to_del)
        return deleted

    async def get_or_set(
        self,
        key: str,
        factory: Callable[[], Awaitable[Any]],
        ttl_seconds: int | None = None,
    ) -> Any:
        """Get cached value or calculate and cache atomically."""
        cached = await self.get(key)
        if cached is not None:
            return cached
        computed = await factory()
        if computed is not None:
            await self.set(key, computed, ttl_seconds=ttl_seconds)
        return computed


# Global cache singleton
cache = CacheService()


# Convenience domain helpers for high-frequency paths
async def get_cached_user(user_id: UUID | str) -> dict[str, Any] | None:
    return await cache.get(f"auth:user:{user_id}")


async def set_cached_user(user_id: UUID | str, user_dict: dict[str, Any], ttl: int = 300) -> None:
    await cache.set(f"auth:user:{user_id}", user_dict, ttl_seconds=ttl)


async def invalidate_cached_user(user_id: UUID | str) -> None:
    await cache.delete(f"auth:user:{user_id}")


async def get_cached_case_access(case_id: UUID | str, user_id: UUID | str) -> str | None:
    return await cache.get(f"perm:case:{case_id}:{user_id}")


async def set_cached_case_access(case_id: UUID | str, user_id: UUID | str, role: str, ttl: int = 120) -> None:
    await cache.set(f"perm:case:{case_id}:{user_id}", role, ttl_seconds=ttl)


async def invalidate_case_access(case_id: UUID | str) -> None:
    await cache.delete_pattern(f"perm:case:{case_id}:*")
