"""OpenAI-compatible asynchronous LLM provider for LegalCase AI."""

import asyncio
import random
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, AsyncIterator, cast

import httpx
from backend.core.config import get_settings
from openai import APIConnectionError, APITimeoutError, AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam


class OpenAICompatibleLLM:
    """Call an OpenAI-compatible chat-completions endpoint (LocalAI/Ollama)."""

    def __init__(
        self,
        *,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        max_retries: int | None = None,
    ) -> None:
        settings = get_settings()
        provider = (settings.llm_provider or "localai").lower()

        if provider == "localai":
            resolved_model = model or settings.localai_model or settings.llm_model
            resolved_key = api_key or settings.localai_api_key or settings.llm_api_key or "localai"
            raw_url = base_url or settings.localai_base_url or settings.llm_base_url
            if not raw_url.rstrip("/").endswith("/v1"):
                resolved_url = raw_url.rstrip("/") + "/v1"
            else:
                resolved_url = raw_url
        elif provider in {"kk_kodekey", "kodekey", "kodekloud", "kloudkey"}:
            resolved_model = (
                model
                or getattr(settings, "kodekey_model", None)
                or getattr(settings, "kloudkey_model", None)
                or settings.llm_model
                or "claude-haiku-5-5"
            )
            resolved_key = (
                api_key
                or getattr(settings, "kodekey_api_key", None)
                or getattr(settings, "kloudkey_api_key", None)
                or getattr(settings, "kodecloud_api_key", None)
                or settings.llm_api_key
            )
            resolved_url = (
                base_url
                or getattr(settings, "kodekey_base_url", None)
                or getattr(settings, "kloudkey_base_url", None)
                or "https://api.ai.kodekloud.com/v1"
            )
        else:
            resolved_model = model or settings.llm_model
            resolved_key = api_key or settings.llm_api_key
            resolved_url = base_url or settings.llm_base_url

        if not resolved_model:
            raise ValueError("LLM_MODEL is missing from the environment.")

        if not resolved_key:
            raise ValueError("LLM_API_KEY is missing from the environment.")

        self.model: str = resolved_model
        self.timeout = settings.llm_timeout_seconds
        self.max_retries = settings.llm_max_retries if max_retries is None else max_retries
        self.client = AsyncOpenAI(
            api_key=resolved_key,
            base_url=resolved_url,
            timeout=httpx.Timeout(float(self.timeout), connect=8.0),
            max_retries=0,
        )

    @staticmethod
    def _retry_delay(exc: Exception, attempt: int) -> float:
        headers = getattr(getattr(exc, "response", None), "headers", {}) or {}
        retry_after = headers.get("retry-after") if hasattr(headers, "get") else None
        try:
            return min(20.0, max(0.0, float(retry_after)))
        except (TypeError, ValueError):
            try:
                date = parsedate_to_datetime(retry_after)
                return min(20.0, max(0.0, (date - datetime.now(timezone.utc)).total_seconds()))
            except (TypeError, ValueError, OverflowError):
                pass
            return min(8.0, 0.5 * (2 ** attempt) + random.uniform(0, 0.25))

    @staticmethod
    def _is_transient(exc: Exception) -> bool:
        code = getattr(exc, "status_code", None)
        return code in (408, 429, 500, 502, 503, 504) or isinstance(
            exc, (APITimeoutError, APIConnectionError, TimeoutError, asyncio.TimeoutError)
        )

    async def _call(self, messages, max_tokens, temperature, response_format=None):
        last_exc = None
        for attempt in range(self.max_retries + 1):
            try:
                request_kwargs = {
                    "model": self.model,
                    "messages": messages,
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                }
                if response_format is not None:
                    request_kwargs["response_format"] = response_format
                response = await self.client.chat.completions.create(
                    **request_kwargs,
                )
                content = response.choices[0].message.content
                if not isinstance(content, str) or not content.strip():
                    raise RuntimeError("The LLM returned an empty response.")
                return content.strip()
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                status_code = getattr(exc, "status_code", None)
                if not self._is_transient(exc) or (
                    isinstance(status_code, int)
                    and 400 <= status_code < 500
                    and status_code not in (408, 429)
                ):
                    break
                if attempt < self.max_retries:
                    await asyncio.sleep(self._retry_delay(exc, attempt))
        raise RuntimeError("LLM request failed after bounded retries.") from last_exc

    async def generate_with_messages(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 1200,
        temperature: float = 0.1,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        typed_messages = cast(list[ChatCompletionMessageParam], messages)
        return await self._call(
            typed_messages, max_tokens, temperature, response_format
        )

    async def stream_with_messages(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 1500,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        """Stream token deltas from chat completion endpoint with connection retry."""
        typed_messages = cast(list[ChatCompletionMessageParam], messages)
        response = None
        last_exc = None
        for attempt in range(self.max_retries + 1):
            try:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=typed_messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    stream=True,
                )
                break
            except Exception as exc:
                last_exc = exc
                status_code = getattr(exc, "status_code", None)
                if not self._is_transient(exc) or (
                    isinstance(status_code, int)
                    and 400 <= status_code < 500
                    and status_code not in (408, 429)
                ):
                    raise
                if attempt < self.max_retries:
                    await asyncio.sleep(self._retry_delay(exc, attempt))
                else:
                    raise RuntimeError("LLM streaming request failed after bounded retries.") from last_exc

        if response is not None:
            async for chunk in response:
                if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

    async def generate(self, prompt: str) -> str:
        return await self.generate_with_messages(
            [{"role": "user", "content": prompt}]
        )

    async def complete(self, prompt: str) -> str:
        """Compatibility wrapper for complete."""
        return await self.generate(prompt)

    async def stream_complete(self, prompt: str) -> AsyncIterator[str]:
        """Compatibility wrapper for stream_complete."""
        async for chunk in self.stream_with_messages(
            [{"role": "user", "content": prompt}]
        ):
            yield chunk

    async def health_check(self) -> bool:
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": "Reply OK."}],
                max_tokens=1,
                temperature=0,
            )
            return bool(response.choices)
        except Exception:  # noqa: BLE001
            return False

    async def aclose(self) -> None:
        """Close the underlying AsyncOpenAI client session."""
        try:
            await self.client.close()
        except Exception:  # noqa: BLE001
            pass

    def close(self) -> None:
        """Synchronous wrapper for close if needed."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(self.aclose())
            else:
                loop.run_until_complete(self.aclose())
        except Exception:  # noqa: BLE001
            pass

