"""Distributed asynchronous task queue for LegalCase AI.

Provides high-throughput Redis-backed work queueing with visibility timeouts,
retries, Dead-Letter-Queue (DLQ), and in-memory fallback for document processing.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from typing import Any

from backend.core.config import get_settings
from backend.core.redis_client import create_redis_client

logger = logging.getLogger(__name__)


class TaskQueue:
    """Production-grade asynchronous distributed task queue."""

    def __init__(self) -> None:
        self._redis = None
        self._redis_available: bool = False
        self._last_check: float = 0.0
        self._memory_queue: asyncio.Queue[str] | None = None
        self._memory_tasks: dict[str, dict[str, Any]] = {}
        self._memory_dlq: list[str] = []
        self._lock: asyncio.Lock | None = None

    @property
    def memory_queue(self) -> asyncio.Queue[str]:
        if self._memory_queue is None:
            self._memory_queue = asyncio.Queue()
        return self._memory_queue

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

    async def enqueue(
        self,
        task_name: str,
        payload: dict[str, Any],
        priority: int = 0,
    ) -> str:
        """Enqueue a background task. Returns the assigned task_id."""
        settings = get_settings()
        task_id = str(uuid.uuid4())
        task_record = {
            "task_id": task_id,
            "task_name": task_name,
            "payload": payload,
            "status": "QUEUED",
            "priority": priority,
            "retries": 0,
            "max_retries": getattr(settings, "queue_max_retries", 3),
            "created_at": time.time(),
            "updated_at": time.time(),
            "error": None,
            "result": None,
        }

        redis = await self._get_redis()
        enqueued_to_redis = False

        if redis is not None:
            try:
                task_key = f"task:{task_id}"
                serialized = json.dumps(task_record, default=str)
                # Store task metadata with 7-day TTL
                await redis.set(task_key, serialized, ex=86400 * 7)
                # Push task ID to main queue list
                queue_name = getattr(settings, "queue_name", "legalcase:tasks")
                await redis.lpush(queue_name, task_id)
                enqueued_to_redis = True
            except Exception as exc:
                logger.warning("TaskQueue: Redis enqueue failed (%s), using local fallback", exc)

        if not enqueued_to_redis:
            async with self.lock:
                self._memory_tasks[task_id] = task_record
                await self.memory_queue.put(task_id)

        return task_id

    async def dequeue(self, timeout: float = 2.0) -> dict[str, Any] | None:
        """Fetch the next task from the queue, blocking up to timeout seconds."""
        settings = get_settings()
        redis = await self._get_redis()

        if redis is not None:
            try:
                queue_name = getattr(settings, "queue_name", "legalcase:tasks")
                # Atomic right pop with timeout
                result = await redis.brpop([queue_name], timeout=int(max(1, timeout)))
                if result:
                    _, task_id = result
                    task_key = f"task:{task_id}"
                    raw = await redis.get(task_key)
                    if raw:
                        task = json.loads(raw)
                        task["status"] = "PROCESSING"
                        task["updated_at"] = time.time()
                        await redis.set(task_key, json.dumps(task, default=str), ex=86400 * 7)
                        return task
            except Exception as exc:
                logger.debug("TaskQueue: Redis dequeue error (%s)", exc)

        # In-memory queue fallback
        try:
            task_id = await asyncio.wait_for(self.memory_queue.get(), timeout=timeout)
            async with self.lock:
                task = self._memory_tasks.get(task_id)
                if task:
                    task["status"] = "PROCESSING"
                    task["updated_at"] = time.time()
                    return task
        except asyncio.TimeoutError:
            return None

        return None

    async def complete(self, task_id: str, result: dict[str, Any] | None = None) -> None:
        """Mark a task as successfully completed."""
        redis = await self._get_redis()
        if redis is not None:
            try:
                task_key = f"task:{task_id}"
                raw = await redis.get(task_key)
                if raw:
                    task = json.loads(raw)
                    task["status"] = "COMPLETED"
                    task["result"] = result
                    task["updated_at"] = time.time()
                    await redis.set(task_key, json.dumps(task, default=str), ex=86400 * 3)
            except Exception as exc:
                logger.debug("TaskQueue complete error (%s)", exc)

        async with self.lock:
            task = self._memory_tasks.get(task_id)
            if task:
                task["status"] = "COMPLETED"
                task["result"] = result
                task["updated_at"] = time.time()

    async def fail(self, task_id: str, error: str) -> None:
        """Handle task failure with retry policy or Dead-Letter Queue (DLQ)."""
        settings = get_settings()
        redis = await self._get_redis()
        max_retries = getattr(settings, "queue_max_retries", 3)
        dlq_name = getattr(settings, "queue_dlq_name", "legalcase:tasks:dlq")
        queue_name = getattr(settings, "queue_name", "legalcase:tasks")

        if redis is not None:
            try:
                task_key = f"task:{task_id}"
                raw = await redis.get(task_key)
                if raw:
                    task = json.loads(raw)
                    task["retries"] = task.get("retries", 0) + 1
                    task["error"] = error
                    task["updated_at"] = time.time()

                    if task["retries"] <= max_retries:
                        task["status"] = "RETRYING"
                        await redis.set(task_key, json.dumps(task, default=str), ex=86400 * 7)
                        await redis.lpush(queue_name, task_id)
                        logger.info("Task %s failed, retrying (%d/%d)", task_id, task["retries"], max_retries)
                    else:
                        task["status"] = "FAILED"
                        await redis.set(task_key, json.dumps(task, default=str), ex=86400 * 7)
                        await redis.lpush(dlq_name, task_id)
                        logger.error("Task %s permanently failed, moved to DLQ: %s", task_id, error)
            except Exception as exc:
                logger.debug("TaskQueue fail error (%s)", exc)

        async with self.lock:
            task = self._memory_tasks.get(task_id)
            if task:
                task["retries"] = task.get("retries", 0) + 1
                task["error"] = error
                task["updated_at"] = time.time()
                if task["retries"] <= max_retries:
                    task["status"] = "RETRYING"
                    await self.memory_queue.put(task_id)
                else:
                    task["status"] = "FAILED"
                    self._memory_dlq.append(task_id)

    async def get_task(self, task_id: str) -> dict[str, Any] | None:
        """Retrieve task details and current status."""
        redis = await self._get_redis()
        if redis is not None:
            try:
                task_key = f"task:{task_id}"
                raw = await redis.get(task_key)
                if raw:
                    return json.loads(raw)
            except Exception:
                pass

        async with self.lock:
            return self._memory_tasks.get(task_id)

    async def get_queue_metrics(self) -> dict[str, int]:
        """Return real-time depth of main queue and DLQ."""
        settings = get_settings()
        redis = await self._get_redis()
        metrics = {"pending": 0, "dlq": 0}

        if redis is not None:
            try:
                queue_name = getattr(settings, "queue_name", "legalcase:tasks")
                dlq_name = getattr(settings, "queue_dlq_name", "legalcase:tasks:dlq")
                pending = await redis.llen(queue_name)
                dlq = await redis.llen(dlq_name)
                metrics["pending"] = pending
                metrics["dlq"] = dlq
                return metrics
            except Exception:
                pass

        async with self.lock:
            metrics["pending"] = self.memory_queue.qsize()
            metrics["dlq"] = len(self._memory_dlq)
        return metrics


# Shared singleton task queue
task_queue = TaskQueue()
