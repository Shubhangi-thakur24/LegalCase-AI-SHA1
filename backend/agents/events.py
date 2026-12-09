"""Lightweight per-case in-memory asyncio event bus for SSE live progress."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any, AsyncIterator, Dict


class AgentEventBus:
    def __init__(self) -> None:
        self._subscribers: Dict[str, set[asyncio.Queue[Dict[str, Any]]]] = defaultdict(set)

    async def publish(self, case_id: str, event: Dict[str, Any]) -> None:
        for queue in list(self._subscribers.get(str(case_id), ())):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            await queue.put(event)

    async def subscribe(self, case_id: str) -> AsyncIterator[Dict[str, Any]]:
        key = str(case_id)
        queue: asyncio.Queue[Dict[str, Any]] = asyncio.Queue(maxsize=64)
        self._subscribers[key].add(queue)
        try:
            while True:
                try:
                    yield await asyncio.wait_for(queue.get(), timeout=20.0)
                except asyncio.TimeoutError:
                    yield {"type": "ping"}
        finally:
            self._subscribers[key].discard(queue)
            if not self._subscribers[key]:
                self._subscribers.pop(key, None)


event_bus = AgentEventBus()
