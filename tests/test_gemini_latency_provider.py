import pytest
from backend.core.config import get_settings
from backend.rag.llm.llm_factory import LLMFactory

def test_gemini_provider_configuration():
    """Verify Gemini settings are parsed and provider is registered in LLMFactory."""
    settings = get_settings()
    assert hasattr(settings, "gemini_api_key")
    assert settings.gemini_model.lower().startswith("gemini")

@pytest.mark.asyncio
async def test_llm_factory_creates_gemini():
    """Verify LLMFactory instantiates GeminiLLM when configured or as primary."""
    llm = LLMFactory.create_provider("gemini")
    assert llm is not None
    assert "gemini" in llm.model.lower()
