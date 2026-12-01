"""Google Gemini API provider via OpenAI-compatible endpoint."""
from __future__ import annotations

import logging
from typing import Any, AsyncIterator
from backend.core.config import get_settings
from backend.rag.llm.llm_provider import OpenAICompatibleLLM

logger = logging.getLogger(__name__)

GEMINI_FALLBACK_MODELS = (
    "gemini-3.1-flash-lite",
    "gemini-3.1-flash-lite-preview",
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-flash-latest",
)


class GeminiLLM(OpenAICompatibleLLM):
    """Google Gemini LLM using the OpenAI-compatible v1beta API endpoint with automatic model resilience."""

    def __init__(
        self,
        *,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> None:
        settings = get_settings()
        resolved_key = (
            api_key
            or getattr(settings, "gemini_api_key", None)
        )
        if not resolved_key or not resolved_key.strip():
            raise ValueError("GEMINI_API_KEY is not configured.")

        resolved_model = (
            model
            or getattr(settings, "gemini_model", None)
            or "gemini-3.1-flash-lite"
        )
        resolved_url = (
            base_url
            or getattr(settings, "gemini_base_url", None)
            or "https://generativelanguage.googleapis.com/v1beta/openai/"
        )

        super().__init__(
            model=resolved_model,
            api_key=resolved_key.strip(),
            base_url=resolved_url,
        )

    async def generate_with_messages(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 1200,
        temperature: float = 0.1,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        original_model = self.model
        models_to_try = [original_model] + [m for m in GEMINI_FALLBACK_MODELS if m != original_model]
        last_exc: Exception | None = None

        for candidate in models_to_try:
            self.model = candidate
            try:
                return await super().generate_with_messages(
                    messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    response_format=response_format,
                )
            except Exception as exc:
                last_exc = exc
                logger.warning("Gemini model %s call failed: %s. Trying next candidate...", candidate, exc)

        self.model = original_model
        raise RuntimeError(f"All Gemini models exhausted. Last error: {last_exc}")

    async def stream_with_messages(
        self,
        messages: list[dict[str, Any]],
        *,
        max_tokens: int = 1500,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        original_model = self.model
        models_to_try = [original_model] + [m for m in GEMINI_FALLBACK_MODELS if m != original_model]
        last_exc: Exception | None = None

        for candidate in models_to_try:
            self.model = candidate
            try:
                streamed_any = False
                async for chunk in super().stream_with_messages(
                    messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                ):
                    streamed_any = True
                    yield chunk
                if streamed_any:
                    return
            except Exception as exc:
                last_exc = exc
                logger.warning("Gemini stream candidate %s failed: %s. Trying next candidate...", candidate, exc)

        self.model = original_model
        logger.info("Gemini streaming candidates exhausted. Attempting generate_with_messages fallback.")
        try:
            full_text = await self.generate_with_messages(
                messages,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            if full_text:
                yield full_text
        except Exception as exc:
            logger.error("Gemini full fallback generation also failed: %s", exc)
            raise RuntimeError(f"Gemini streaming and generation exhausted: {last_exc or exc}") from exc
