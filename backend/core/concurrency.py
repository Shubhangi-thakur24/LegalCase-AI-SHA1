"""Concurrency and throttling guardrails for AI inference and external APIs.

Prevents sudden surges of 5,000 concurrent users from triggering API provider 429
rate limit storms, request drops, and connection exhaustion.
"""

from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from typing import AsyncIterator

from backend.core.config import get_settings

logger = logging.getLogger(__name__)


class ConcurrencyGovernor:
    """Manages global semaphore gates and concurrency metrics for AI inference."""

    def __init__(self, limit: int | None = None) -> None:
        self._limit = limit or get_settings().llm_concurrency_limit
        self._semaphore: asyncio.Semaphore | None = None
        self._active_count = 0
        self._waiting_count = 0
        self._total_requests = 0
        self._lock: asyncio.Lock | None = None

    @property
    def semaphore(self) -> asyncio.Semaphore:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self._limit)
        return self._semaphore

    @property
    def lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    @property
    def limit(self) -> int:
        return self._limit

    @property
    def active(self) -> int:
        return self._active_count

    @property
    def waiting(self) -> int:
        return self._waiting_count

    @asynccontextmanager
    async def acquire(self, timeout: float = 30.0) -> AsyncIterator[None]:
        """Acquire a concurrency slot with timeout, preventing unbounded queueing."""
        async with self.lock:
            self._waiting_count += 1
            self._total_requests += 1

        t0 = time.time()
        acquired = False
        try:
            await asyncio.wait_for(self.semaphore.acquire(), timeout=timeout)
            acquired = True
            async with self.lock:
                self._waiting_count -= 1
                self._active_count += 1
            yield
        except asyncio.TimeoutError:
            async with self.lock:
                self._waiting_count -= 1
            logger.warning(
                "LLM concurrency governor timeout (waited %.2fs, %d active, %d waiting)",
                time.time() - t0,
                self._active_count,
                self._waiting_count,
            )
            raise TimeoutError("AI inference capacity reached. Request timed out in queue.") from None
        finally:
            if acquired:
                async with self.lock:
                    self._active_count -= 1
                self.semaphore.release()

    def get_metrics(self) -> dict[str, int]:
        """Return real-time concurrency metrics."""
        return {
            "concurrency_limit": self._limit,
            "active_inferences": self._active_count,
            "waiting_in_queue": self._waiting_count,
            "total_requests": self._total_requests,
        }


# Global inference governor singleton
llm_governor = ConcurrencyGovernor()
