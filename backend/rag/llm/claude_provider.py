"""Anthropic Claude API provider via OpenAI-compatible endpoint."""
from __future__ import annotations

from backend.core.config import get_settings
from backend.rag.llm.llm_provider import OpenAICompatibleLLM


class ClaudeLLM(OpenAICompatibleLLM):
    def __init__(self, *, model: str | None = None, api_key: str | None = None, base_url: str | None = None):
        settings = get_settings()
        resolved_key = api_key or getattr(settings, 'claude_api_key', None)
        if not resolved_key:
            raise ValueError("CLAUDE_API_KEY is not configured.")
        resolved_model = model or getattr(settings, 'claude_model', None) or "claude-haiku-5"
        resolved_url = base_url or getattr(settings, 'claude_base_url', None) or "https://api.anthropic.com/v1"
        super().__init__(model=resolved_model, api_key=resolved_key, base_url=resolved_url)
