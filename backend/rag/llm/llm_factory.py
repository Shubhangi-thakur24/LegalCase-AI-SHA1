from __future__ import annotations

import logging
from typing import Any

from backend.core.config import get_settings
from backend.rag.llm.huggingface_api_provider import HuggingFaceAPILLM
from backend.rag.llm.huggingface_provider import HuggingFaceLLM
from backend.rag.llm.llm_provider import OpenAICompatibleLLM
from backend.rag.llm.bharat_gguf_provider import BharatGGUFProvider
from backend.rag.llm.claude_provider import ClaudeLLM
from backend.rag.llm.gemini_provider import GeminiLLM
from backend.rag.llm.failover_provider import FailoverLLM

logger = logging.getLogger(__name__)


class LLMFactory:
    """Construct the LLM implementation selected in application settings."""

    @classmethod
    def create_provider(cls, provider: str) -> Any:
        """Create a specific provider directly by name."""
        p = provider.strip().lower()
        if p == "gemini":
            return GeminiLLM()
        if p in {"kk_kodekey", "kodekey", "kodekloud"}:
            return OpenAICompatibleLLM()
        if p == "claude":
            return ClaudeLLM()
        if p == "bharat_gguf":
            return BharatGGUFProvider()
        return OpenAICompatibleLLM()

    @staticmethod
    def create() -> Any:
        """Return the configured provider with automatic fallback and diagnostics."""
        settings = get_settings()
        provider = (getattr(settings, "llm_provider", None) or "claude").strip().lower()

        # Check if Gemini fallback is configured
        gemini_fallback: GeminiLLM | None = None
        if getattr(settings, "gemini_api_key", None):
            try:
                gemini_fallback = GeminiLLM()
            except Exception as exc:
                logger.warning("Gemini provider failed to initialize: %s", exc)

        # Primary provider attempt
        if provider == "gemini":
            if gemini_fallback is not None:
                return gemini_fallback
            try:
                return GeminiLLM()
            except Exception as exc:
                logger.warning("Configured provider 'gemini' failed to initialize: %s", exc)

        elif provider in {"kk_kodekey", "kodekey", "kodekloud"}:
            try:
                primary_llm = OpenAICompatibleLLM()
                if gemini_fallback is not None:
                    return FailoverLLM(primary=primary_llm, fallback=gemini_fallback)
                return primary_llm
            except Exception as exc:
                logger.warning("Configured provider '%s' failed to initialize: %s", provider, exc)
                if gemini_fallback is not None:
                    logger.info("Failing over directly to GeminiLLM as primary initialization failed.")
                    return gemini_fallback

        elif provider == "claude":
            try:
                primary_llm = ClaudeLLM()
                if gemini_fallback is not None:
                    return FailoverLLM(primary=primary_llm, fallback=gemini_fallback)
                return primary_llm
            except Exception as exc:
                logger.warning("Configured provider 'claude' failed to initialize: %s", exc)

        elif provider == "huggingface_api":
            try:
                return HuggingFaceAPILLM()
            except Exception as exc:
                logger.warning("Configured provider 'huggingface_api' failed to initialize: %s", exc)

        elif provider == "huggingface":
            try:
                return HuggingFaceLLM()
            except Exception as exc:
                logger.warning("Configured provider 'huggingface' failed to initialize: %s", exc)

        elif provider == "bharat_gguf":
            try:
                return BharatGGUFProvider()
            except Exception as exc:
                logger.warning("Configured provider 'bharat_gguf' failed to initialize: %s", exc)

        elif provider in {"localai", "ollama"}:
            try:
                primary_llm = OpenAICompatibleLLM()
                if gemini_fallback is not None:
                    return FailoverLLM(primary=primary_llm, fallback=gemini_fallback)
                return primary_llm
            except Exception as exc:
                logger.warning("Configured provider '%s' failed to initialize: %s", provider, exc)

        # Fallback chain
        logger.info("Engaging LLM fallback chain...")
        fallback_errors: list[str] = []

        if gemini_fallback is not None:
            return gemini_fallback

        if provider != "claude" and getattr(settings, "claude_api_key", None):
            try:
                return ClaudeLLM()
            except Exception as exc:
                fallback_errors.append(f"claude: {exc}")

        if provider != "bharat_gguf" and getattr(settings, "bharat_gguf_model_path", None):
            try:
                return BharatGGUFProvider()
            except Exception as exc:
                fallback_errors.append(f"bharat_gguf: {exc}")

        if provider != "huggingface_api" and getattr(settings, "huggingface_api_key", None):
            try:
                return HuggingFaceAPILLM()
            except Exception as exc:
                fallback_errors.append(f"huggingface_api: {exc}")

        if provider not in {"kk_kodekey", "kodekey", "kodekloud"} and (
            getattr(settings, "kodekey_api_key", None) or getattr(settings, "kodecloud_api_key", None)
        ):
            try:
                return OpenAICompatibleLLM(
                    model=getattr(settings, "kodekey_model", None) or "claude-haiku-5-5",
                    api_key=getattr(settings, "kodekey_api_key", None) or getattr(settings, "kodecloud_api_key", None),
                    base_url=getattr(settings, "kodekey_base_url", None) or "https://api.ai.kodekloud.com/v1",
                )
            except Exception as exc:
                fallback_errors.append(f"kodekey: {exc}")

        try:
            return OpenAICompatibleLLM()
        except Exception as exc:
            fallback_errors.append(f"openai_compatible: {exc}")

        error_summary = "; ".join(fallback_errors)
        logger.error("All LLM providers in fallback chain failed: %s", error_summary)
        raise ValueError(
            f"No LLM provider available. Configured '{provider}' and fallbacks failed: {error_summary}"
        )
