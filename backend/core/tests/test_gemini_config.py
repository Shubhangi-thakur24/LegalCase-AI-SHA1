from backend.core.config import Settings


def test_gemini_settings_defaults():
    settings = Settings(
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        jwt_secret_key="a" * 32,
        gemini_api_key="test-gemini-key",
    )
    assert settings.gemini_api_key == "test-gemini-key"
    assert settings.gemini_model == "gemini-2.5-flash"
    assert "generativelanguage.googleapis.com" in settings.gemini_base_url


def test_gemini_llm_provider_validation():
    settings = Settings(
        database_url="postgresql+asyncpg://user:pass@localhost/db",
        jwt_secret_key="a" * 32,
        llm_provider="gemini",
    )
    assert settings.llm_provider == "gemini"
