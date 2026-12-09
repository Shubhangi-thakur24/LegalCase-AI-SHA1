from __future__ import annotations

import logging
import os
import threading
from typing import Any

from backend.core.config import get_settings
from backend.rag.llm.failover_provider import FailoverLLM
from backend.rag.llm.llm_provider import OpenAICompatibleLLM

logger = logging.getLogger(__name__)


class _SharedLLMClient:
    """Reuse provider connections while allowing request code to release its handle."""

    def __init__(self, provider: Any) -> None:
        self._provider = provider

    def __getattr__(self, name: str) -> Any:
        return getattr(self._provider, name)

    def close(self) -> None:
        pass

    async def aclose(self) -> None:
        pass


class LLMFactory:
    """Construct the configured provider, keeping selected KodeKey calls on KodeKey."""

    _shared_provider: Any | None = None
    _shared_client: _SharedLLMClient | None = None
    _client_lock = threading.Lock()

    @classmethod
    def create_provider(cls, provider: str) -> Any:
        """Create a specific provider directly by name with lazy loading."""
        p = provider.strip().lower()
        if p == "gemini":
            gemini = cls._try_init_gemini()
            if gemini is None:
                raise ValueError("Gemini provider requested, but GEMINI_API_KEY is missing or invalid.")
            return gemini
        if p in {"kk_kodekey", "kodekey", "kodekloud", "kloudkey"}:
            return cls._try_init_kodekey()
        if p == "claude":
            from backend.rag.llm.claude_provider import ClaudeLLM
            return ClaudeLLM()
        if p == "bharat_gguf":
            from backend.rag.llm.bharat_gguf_provider import BharatGGUFProvider
            return BharatGGUFProvider()
        if p == "huggingface":
            from backend.rag.llm.huggingface_provider import HuggingFaceLLM
            return HuggingFaceLLM()
        if p == "huggingface_api":
            from backend.rag.llm.huggingface_api_provider import HuggingFaceAPILLM
            return HuggingFaceAPILLM()
        return OpenAICompatibleLLM()

    @classmethod
    def create(cls) -> Any:
        if cls._shared_client is None:
            with cls._client_lock:
                if cls._shared_client is None:
                    cls._shared_provider = cls._create_provider_chain()
                    cls._shared_client = _SharedLLMClient(cls._shared_provider)
        return cls._shared_client

    @classmethod
    async def close_cached(cls) -> None:
        with cls._client_lock:
            provider, cls._shared_provider = cls._shared_provider, None
            cls._shared_client = None
        close = getattr(provider, "aclose", None) or getattr(provider, "close", None)
        if callable(close):
            result = close()
            if hasattr(result, "__await__"):
                await result

    @classmethod
    def _create_provider_chain(cls) -> Any:
        """Return the configured provider; KodeKey runs without model-provider failover."""
        settings = get_settings()
        provider = (getattr(settings, "llm_provider", None) or "gemini").strip().lower()

        if provider in {"kk_kodekey", "kodekey", "kodekloud", "kloudkey"}:
            kodekey_llm = cls._try_init_kodekey()
            if kodekey_llm is None:
                raise ValueError("KodeKey is selected but its API key or endpoint is unavailable.")
            return kodekey_llm

        gemini_llm = cls._try_init_gemini()
        kodekey_llm = cls._try_init_kodekey()
        hf_llm = cls._try_init_huggingface()

        # Gemini mode uses KodeKey as the sole remote fallback.
        if provider == "gemini":
            if gemini_llm is not None:
                chain = cls._chain_providers([gemini_llm, kodekey_llm])
                return chain if chain is not None else gemini_llm
            logger.warning(
                "LLM_PROVIDER is set to 'gemini' but Gemini failed to initialize. "
                "Verify GEMINI_API_KEY is set in your environment."
            )

        # 2. Custom primary provider with Gemini as top-priority fallback
        primary_llm = cls._build_primary(provider, settings)
        fallbacks = [
            llm
            for llm in (
                gemini_llm if provider != "gemini" else None,
                kodekey_llm if provider not in {"kk_kodekey", "kodekey", "kodekloud", "kloudkey"} else None,
                hf_llm if provider != "huggingface_api" else None,
            )
            if llm is not None
        ]

        if primary_llm is None:
            logger.warning("Primary provider '%s' unavailable; falling back to available chain.", provider)
            chain = cls._chain_providers(fallbacks)
            if chain is not None:
                return chain
            raise ValueError(
                f"No LLM provider available. Configured provider '{provider}' and all fallbacks exhausted."
            )

        chain = cls._chain_providers([primary_llm, *fallbacks])
        return chain if chain is not None else primary_llm

    @classmethod
    def _try_init_gemini(cls) -> Any:
        """Try to initialize Gemini provider from settings or standard environment variables."""
        settings = get_settings()
        api_key = (
            getattr(settings, "gemini_api_key", None)
            or os.getenv("GEMINI_API_KEY")
            or os.getenv("GOOGLE_API_KEY")
        )
        if api_key and str(api_key).strip():
            # Ensure downstream GeminiLLM sees the resolved key in os.environ if loaded via settings
            os.environ.setdefault("GEMINI_API_KEY", str(api_key).strip())
            try:
                from backend.rag.llm.gemini_provider import GeminiLLM
                return GeminiLLM()
            except Exception as exc:
                logger.warning("Gemini provider failed to initialize: %s", exc)
        return None

    @classmethod
    def _try_init_kodekey(cls) -> Any:
        """Try to initialize KodeKey OpenAI-compatible provider."""
        settings = get_settings()
        key = next((value.strip() for value in (
            getattr(settings, "kodekey_api_key", None),
            getattr(settings, "kloudkey_api_key", None),
            getattr(settings, "kodecloud_api_key", None),
            os.getenv("KODEKEY_API_KEY"),
            os.getenv("KLOUDKEY_API_KEY"),
            os.getenv("KODECLOUD_API_KEY"),
        ) if isinstance(value, str) and value.strip()), None)
        if key and str(key).strip():
            try:
                return OpenAICompatibleLLM(
                    model=getattr(settings, "kodekey_model", None) or "claude-haiku-5-5",
                    api_key=str(key).strip(),
                    base_url=getattr(settings, "kodekey_base_url", None) or "https://api.ai.kodekloud.com/v1",
                )
            except Exception as exc:
                logger.warning("KodeKey provider failed to initialize: %s", exc)
        return None

    @classmethod
    def _try_init_huggingface(cls) -> Any:
        """Try to initialize HuggingFace Inference Providers."""
        settings = get_settings()
        hf_key = getattr(settings, "huggingface_api_key", None) or os.getenv("HUGGINGFACE_API_KEY")
        hf_model = getattr(settings, "huggingface_model", None) or os.getenv("HUGGINGFACE_MODEL")
        if hf_key and hf_model:
            try:
                from backend.rag.llm.huggingface_api_provider import HuggingFaceAPILLM
                return HuggingFaceAPILLM()
            except Exception as exc:
                logger.warning("HuggingFace provider failed to initialize: %s", exc)
        return None

    @classmethod
    def _chain_providers(cls, providers: list[Any]) -> Any:
        """Chain non-None providers into a FailoverLLM hierarchy."""
        valid = [p for p in providers if p is not None]
        if not valid:
            return None
        chain = valid[-1]
        for p in reversed(valid[:-1]):
            chain = FailoverLLM(primary=p, fallback=chain)
        return chain

    @classmethod
    def _build_primary(cls, provider: str, settings: Any) -> Any:
        """Build the primary provider based on configuration."""
        try:
            if provider == "gemini":
                return cls._try_init_gemini()
            if provider in {"kk_kodekey", "kodekey", "kodekloud", "kloudkey"}:
                return cls._try_init_kodekey()
            if provider == "claude":
                from backend.rag.llm.claude_provider import ClaudeLLM
                return ClaudeLLM()
            if provider == "huggingface_api":
                from backend.rag.llm.huggingface_api_provider import HuggingFaceAPILLM
                return HuggingFaceAPILLM()
            if provider == "huggingface":
                from backend.rag.llm.huggingface_provider import HuggingFaceLLM
                return HuggingFaceLLM()
            if provider == "bharat_gguf":
                from backend.rag.llm.bharat_gguf_provider import BharatGGUFProvider
                return BharatGGUFProvider()
            if provider in {"localai", "ollama"}:
                return OpenAICompatibleLLM()
        except Exception as exc:
            logger.warning("Configured provider '%s' failed to initialize: %s", provider, exc)
        return None
