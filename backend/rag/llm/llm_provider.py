"""OpenAI-compatible asynchronous LLM provider for KanoonDrishti AI."""

import asyncio
from typing import Any, cast

from backend.core.config import get_settings
from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam


class OpenAICompatibleLLM:
    """Call an OpenAI-compatible chat-completions endpoint (LocalAI/Ollama)."""

    def __init__(
        self,
        *,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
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
        self.max_retries = settings.llm_max_retries
        self.client = AsyncOpenAI(
            api_key=resolved_key,
            base_url=resolved_url,
            timeout=self.timeout,
            max_retries=0,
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
                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (attempt + 1))
        raise RuntimeError(f"LLM request failed: {last_exc}")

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

    async def generate(self, prompt: str) -> str:
        return await self.generate_with_messages(
            [{"role": "user", "content": prompt}]
        )

    async def health_check(self) -> bool:
        try:
            await self.client.models.list()
            return True
        except Exception:  # noqa: BLE001
            return False
