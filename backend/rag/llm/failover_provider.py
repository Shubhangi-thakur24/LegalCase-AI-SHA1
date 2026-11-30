"""Resilient Failover LLM provider with token/quota circuit breaker."""
from __future__ import annotations

import asyncio
import inspect
import logging
import time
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
            "Primary LLM marked on cooldown for %ds due to token/quota limit: %s",
            self.cooldown_seconds,
            reason,
        )

    @staticmethod
    def _is_failover_trigger(exc: Exception) -> bool:
        """Identify token limit, rate limit, quota, context window, or provider outages."""
        err_str = str(exc).lower()
        triggers = (
            "429",
            "422",
            "rate limit",
            "rate_limit",
            "token limit",
            "tokens per minute",
            "tpm",
            "quota",
            "exhausted",
            "budget",
            "exceededbudget",
            "over budget",
            "insufficient_quota",
            "credit",
            "payment",
            "402",
            "401",
            "403",
            "context_length_exceeded",
            "maximum context length",
            "500",
            "503",
            "502",
            "unavailable",
            "connection refused",
            "timeout",
        )
        return any(t in err_str for t in triggers)

    async def generate_with_messages(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 1200,
        temperature: float = 0.1,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        if not self._is_primary_on_cooldown():
            try:
                return await self.primary.generate_with_messages(
                    messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    response_format=response_format,
                )
            except Exception as exc:
                if self._is_failover_trigger(exc):
                    self._mark_primary_rate_limited(str(exc))
                else:
                    logger.warning("Primary LLM non-quota error: %s. Engaging Gemini fallback.", exc)
                    self._mark_primary_rate_limited(str(exc))

        logger.info("Routing LLM request to fallback provider (%s)", getattr(self.fallback, "model", "gemini"))
        return await self.fallback.generate_with_messages(
            messages,
            max_tokens=max_tokens,
            temperature=temperature,
            response_format=response_format,
        )

    async def stream_with_messages(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 1500,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        """Stream token deltas from primary or failover directly to fallback."""
        streamed_any = False
        if not self._is_primary_on_cooldown() and hasattr(self.primary, "stream_with_messages"):
            try:
                async for chunk in self.primary.stream_with_messages(
                    messages, max_tokens=max_tokens, temperature=temperature
                ):
                    streamed_any = True
                    yield chunk
                if streamed_any:
                    return
            except Exception as exc:
                if self._is_failover_trigger(exc):
                    self._mark_primary_rate_limited(str(exc))
                else:
                    logger.warning("Primary LLM streaming error: %s. Engaging fallback.", exc)
                    self._mark_primary_rate_limited(str(exc))
                if streamed_any:
                    # Tokens were already emitted; do not repeat from scratch via fallback
                    logger.warning("Primary LLM aborted mid-stream; preserving streamed content.")
                    return

        logger.info("Routing streaming LLM request to fallback provider (%s)", getattr(self.fallback, "model", "gemini"))
        if hasattr(self.fallback, "stream_with_messages"):
            async for chunk in self.fallback.stream_with_messages(
                messages, max_tokens=max_tokens, temperature=temperature
            ):
                yield chunk
        elif hasattr(self.fallback, "generate_with_messages"):
            full_text = await self.fallback.generate_with_messages(
                messages, max_tokens=max_tokens, temperature=temperature
            )
            if full_text:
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
