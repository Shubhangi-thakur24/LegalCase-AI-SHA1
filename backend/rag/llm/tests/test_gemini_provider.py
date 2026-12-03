from unittest.mock import patch, MagicMock
import pytest
from backend.rag.llm.gemini_provider import GeminiLLM


def test_gemini_provider_initialization():
    with patch("backend.rag.llm.gemini_provider.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            gemini_api_key="test-gemini-key",
            gemini_model="gemini-2.5-flash",
            gemini_base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            llm_timeout_seconds=30,
            llm_max_retries=1,
            llm_provider="gemini",
        )
        provider = GeminiLLM()
        assert provider.model == "gemini-2.5-flash"
        assert str(provider.client.base_url).startswith("https://generativelanguage.googleapis.com")


def test_gemini_provider_missing_key_raises_error():
    with patch("backend.rag.llm.gemini_provider.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            gemini_api_key=None,
            gemini_model="gemini-2.5-flash",
            gemini_base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            llm_provider="gemini",
        )
        with pytest.raises(ValueError, match="GEMINI_API_KEY is not configured"):
            GeminiLLM()
