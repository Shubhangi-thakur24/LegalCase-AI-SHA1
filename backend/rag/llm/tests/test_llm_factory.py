from unittest.mock import patch, MagicMock
from backend.rag.llm.llm_factory import LLMFactory
from backend.rag.llm.failover_provider import FailoverLLM
from backend.rag.llm.gemini_provider import GeminiLLM


def test_factory_returns_failover_when_gemini_key_present():
    with patch("backend.rag.llm.llm_factory.get_settings") as mock_settings, \
         patch("backend.rag.llm.gemini_provider.get_settings") as mock_gem_settings, \
         patch("backend.rag.llm.llm_provider.get_settings") as mock_llm_settings:
        
        shared_settings = MagicMock(
            llm_provider="kk_kodekey",
            kodekey_api_key="mock-kodekey",
            kloudkey_api_key=None,
            kodecloud_api_key=None,
            kodekey_base_url="https://api.ai.kodekloud.com/v1",
            kodekey_model="claude-haiku-5-5",
            gemini_api_key="mock-gemini-key",
            gemini_model="gemini-2.5-flash",
            gemini_base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            llm_timeout_seconds=30,
            llm_max_retries=1,
            llm_model=None,
            llm_api_key=None,
            huggingface_api_key=None,
            huggingface_model=None,
        )
        mock_settings.return_value = shared_settings
        mock_gem_settings.return_value = shared_settings
        mock_llm_settings.return_value = shared_settings

        llm = LLMFactory.create()
        assert isinstance(llm, FailoverLLM)
        assert isinstance(llm.fallback, GeminiLLM)


def test_factory_returns_gemini_when_provider_is_gemini():
    with patch("backend.rag.llm.llm_factory.get_settings") as mock_settings, \
         patch("backend.rag.llm.gemini_provider.get_settings") as mock_gem_settings:
        
        shared_settings = MagicMock(
            llm_provider="gemini",
            gemini_api_key="mock-gemini-key",
            gemini_model="gemini-2.5-flash",
            gemini_base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            kodekey_api_key=None,
            kloudkey_api_key=None,
            kodecloud_api_key=None,
            huggingface_api_key=None,
            huggingface_model=None,
            llm_timeout_seconds=30,
            llm_max_retries=1,
        )
        mock_settings.return_value = shared_settings
        mock_gem_settings.return_value = shared_settings

        llm = LLMFactory.create()
        assert isinstance(llm, GeminiLLM)


def test_kodekey_provider_accepts_legacy_kodekloud_key_alias(monkeypatch):
    with patch("backend.rag.llm.llm_factory.get_settings") as mock_settings, \
         patch("backend.rag.llm.llm_provider.get_settings") as mock_llm_settings:
        shared_settings = MagicMock(
            llm_provider="kk_kodekey",
            kodekey_api_key=None,
            kloudkey_api_key="mock-kodekloud-key",
            kodecloud_api_key=None,
            kodekey_base_url="https://api.ai.kodekloud.com/v1",
            kodekey_model="claude-haiku-5-5",
            gemini_api_key=None,
            huggingface_api_key=None,
            huggingface_model=None,
            llm_timeout_seconds=30,
            llm_max_retries=1,
            llm_model=None,
            llm_api_key=None,
        )
        mock_settings.return_value = shared_settings
        mock_llm_settings.return_value = shared_settings
        llm = LLMFactory._try_init_kodekey()
        assert llm.model == "claude-haiku-5-5"
