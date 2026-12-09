"""Google Gemini through its OpenAI-compatible endpoint."""
from __future__ import annotations

from backend.core.config import get_settings
from backend.rag.llm.llm_provider import OpenAICompatibleLLM


class GeminiLLM(OpenAICompatibleLLM):
    """Use the configured Gemini model; provider failover is handled centrally."""

    def __init__(
        self,
        *,
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        max_retries: int | None = None,
    ) -> None:
        settings = get_settings()
        key = api_key or getattr(settings, "gemini_api_key", None)
        if not key or not key.strip():
            raise ValueError("GEMINI_API_KEY is not configured.")
        super().__init__(
            model=model or getattr(settings, "gemini_model", None) or "gemini-3.5-flash-lite",
            api_key=key.strip(),
            base_url=base_url or getattr(settings, "gemini_base_url", None)
            or "https://generativelanguage.googleapis.com/v1beta/openai/",
            max_retries=max_retries,
        )
