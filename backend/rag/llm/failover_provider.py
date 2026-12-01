"""Resilient Failover LLM provider with token/quota circuit breaker."""
from __future__ import annotations

import asyncio
import inspect
import logging
import time
import uuid
from typing import Any, AsyncIterator

logger = logging.getLogger(__name__)


class FailoverLLM:
    """Wraps primary and fallback LLMs, auto-failing over upon token limits or errors."""

    def __init__(
        self,
        *,
        primary: Any,
        fallback: Any,
        cooldown_seconds: int = 300,
    ) -> None:
        self.primary = primary
        self.fallback = fallback
        self.cooldown_seconds = cooldown_seconds
        self._primary_disabled_until: float = 0.0

    @property
    def model(self) -> str:
        if self._is_primary_on_cooldown():
            return f"{getattr(self.fallback, 'model', 'fallback')} (failover active)"
        return f"{getattr(self.primary, 'model', 'primary')} [fallback: {getattr(self.fallback, 'model', 'gemini')}]"

    def _is_primary_on_cooldown(self) -> bool:
        return time.time() < self._primary_disabled_until

    def _mark_primary_rate_limited(self, reason: str) -> None:
        self._primary_disabled_until = time.time() + self.cooldown_seconds
        logger.warning(
            "Primary LLM marked on cooldown.",
            extra={"cooldown_seconds": self.cooldown_seconds, "failure_type": reason},
        )

    async def generate_with_messages(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 1200,
        temperature: float = 0.1,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        if not self._is_primary_on_cooldown():
            started = time.perf_counter()
            try:
                answer = await self.primary.generate_with_messages(
                    messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    response_format=response_format,
                )
                if not isinstance(answer, str) or not answer.strip():
                    raise RuntimeError("The primary provider returned an empty response.")
                logger.info("LLM completion succeeded.", extra={
                    "provider": type(self.primary).__name__, "model": getattr(self.primary, "model", None),
                    "fallback_used": False, "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                })
                return answer
            except Exception as exc:
                self._mark_primary_rate_limited(type(exc).__name__)

        logger.info("Routing LLM request to fallback provider (%s)", getattr(self.fallback, "model", "gemini"))
        request_id = uuid.uuid4().hex
        started = time.perf_counter()
        try:
            answer = await self.fallback.generate_with_messages(
                messages, max_tokens=max_tokens, temperature=temperature,
                response_format=response_format,
            )
            if not isinstance(answer, str) or not answer.strip():
                raise RuntimeError("The fallback provider returned an empty response.")
            logger.info("LLM completion succeeded.", extra={
                "provider": type(self.fallback).__name__, "model": getattr(self.fallback, "model", None),
                "fallback_used": True, "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            })
            return answer
        except Exception as exc:
            logger.error("LLM providers unavailable.", extra={
                "request_id": request_id, "primary_failure": "provider_error",
                "fallback_failure": type(exc).__name__,
            })
            raise RuntimeError(f"LLM providers unavailable. Reference: {request_id}") from None

    async def stream_with_messages(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 1500,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        """Stream token deltas from primary or failover directly to fallback."""
        streamed_any = False
        started = time.perf_counter()
        if not self._is_primary_on_cooldown() and hasattr(self.primary, "stream_with_messages"):
            try:
                async for chunk in self.primary.stream_with_messages(
                    messages, max_tokens=max_tokens, temperature=temperature
                ):
                    if chunk:
                        streamed_any = True
                        yield chunk
                if streamed_any:
                    logger.info("LLM stream completed.", extra={
                        "provider": type(self.primary).__name__, "model": getattr(self.primary, "model", None),
                        "fallback_used": False, "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                    })
                    return
            except Exception as exc:
                self._mark_primary_rate_limited(type(exc).__name__)
                if streamed_any:
                    raise RuntimeError("Primary LLM stream ended after partial output.") from exc

        logger.info("Routing streaming LLM request to fallback provider (%s)", getattr(self.fallback, "model", "gemini"))
        if hasattr(self.fallback, "stream_with_messages"):
            fallback_started = time.perf_counter()
            fallback_streamed = False
            try:
                async for chunk in self.fallback.stream_with_messages(
                    messages, max_tokens=max_tokens, temperature=temperature
                ):
                    fallback_streamed = bool(chunk) or fallback_streamed
                    yield chunk
                if not fallback_streamed:
                    raise RuntimeError("The fallback provider returned an empty stream.")
                logger.info("LLM stream completed.", extra={
                    "provider": type(self.fallback).__name__, "model": getattr(self.fallback, "model", None),
                    "fallback_used": True, "latency_ms": round((time.perf_counter() - fallback_started) * 1000, 2),
                })
            except Exception as exc:
                request_id = uuid.uuid4().hex
                logger.error("LLM streaming providers unavailable.", extra={
                    "request_id": request_id, "fallback_failure": type(exc).__name__,
                })
                raise RuntimeError(f"LLM providers unavailable. Reference: {request_id}") from None
        elif hasattr(self.fallback, "generate_with_messages"):
            full_text = await self.fallback.generate_with_messages(
                messages, max_tokens=max_tokens, temperature=temperature
            )
            if not isinstance(full_text, str) or not full_text.strip():
                raise RuntimeError("The fallback provider returned an empty response.")
            yield full_text

    async def generate(self, prompt: str) -> str:
        return await self.generate_with_messages([{"role": "user", "content": prompt}])

    async def complete(self, prompt: str) -> str:
        """Compatibility wrapper for complete."""
        return await self.generate(prompt)

    async def stream_complete(self, prompt: str) -> AsyncIterator[str]:
        """Compatibility wrapper for stream_complete."""
        async for chunk in self.stream_with_messages([{"role": "user", "content": prompt}]):
            yield chunk

    async def health_check(self) -> bool:
        if hasattr(self.primary, "health_check") and not self._is_primary_on_cooldown():
            try:
                if await self.primary.health_check():
                    return True
            except Exception:
                pass
        if hasattr(self.fallback, "health_check"):
            try:
                return await self.fallback.health_check()
            except Exception:
                pass
        return False

    async def aclose(self) -> None:
        for prov in (self.primary, self.fallback):
            for method_name in ("aclose", "close"):
                fn = getattr(prov, method_name, None)
                if callable(fn):
                    try:
                        res = fn()
                        if inspect.isawaitable(res):
                            await res
                    except Exception:
                        pass

    def close(self) -> None:
        for prov in (self.primary, self.fallback):
            fn = getattr(prov, "close", None)
            if callable(fn):
                try:
                    if inspect.iscoroutinefunction(fn):
                        try:
                            loop = asyncio.get_running_loop()
                            loop.create_task(fn())
                        except RuntimeError:
                            pass
                        continue
                    res = fn()
                    if inspect.isawaitable(res):
                        res.close()
                except Exception:
                    pass
