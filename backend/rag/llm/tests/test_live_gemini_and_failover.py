from backend.core.config import get_settings
from backend.rag.llm.gemini_provider import GeminiLLM
from backend.rag.llm.failover_provider import FailoverLLM
from backend.rag.llm.llm_factory import LLMFactory


def test_live_configuration_and_gemini_initialization():
    settings = get_settings()
    assert settings.gemini_api_key, "GEMINI_API_KEY must be configured in .env"
    assert settings.gemini_model in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite")
    assert "generativelanguage.googleapis.com" in settings.gemini_base_url

    gemini = GeminiLLM()
    assert gemini.model in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite")
    assert str(gemini.client.base_url).startswith("https://generativelanguage.googleapis.com")


def test_live_factory_returns_configured_llm():
    settings = get_settings()
    llm = LLMFactory.create()
    if settings.llm_provider == "gemini":
        assert isinstance(llm, GeminiLLM)
        assert "gemini" in llm.model.lower()
    else:
        assert isinstance(llm, (FailoverLLM, GeminiLLM))
