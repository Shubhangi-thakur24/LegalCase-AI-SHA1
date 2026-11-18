"""Resilient Failover LLM provider with token/quota circuit breaker."""
from __future__ import annotations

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
        cooldown_seconds: int = 60,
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
            "token limit",
            "tokens per minute",
            "tpm",
            "quota",
            "budget",
            "exceededbudget",
            "over budget",
            "insufficient_quota",
            "credit",
            "payment",
            "402",
            "context_length_exceeded",
            "maximum context length",
            "503",
            "502",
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
        if not self._is_primary_on_cooldown() and hasattr(self.primary, "stream_with_messages"):
            try:
                streamed_any = False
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
            if hasattr(prov, "aclose"):
                try:
                    await prov.aclose()
                except Exception:
                    pass

    def close(self) -> None:
        for prov in (self.primary, self.fallback):
            if hasattr(prov, "close"):
                try:
                    prov.close()
                except Exception:
                    pass
