from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "LegalCase AI"
    environment: str = "development"
    log_level: str = "INFO"
    database_url: str
    test_database_url: str | None = None
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_upload_size_mb: int = 20
    max_document_pages: int = 300
    rate_limit_per_minute: int = 60
    redis_url: str = "redis://localhost:6379/0"
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection_name: str = "legal_document_chunks"
    qdrant_api_key: str | None = None
    llm_provider: str = "localai"
    llm_model: str | None = None
    llm_api_key: str | None = None
    llm_base_url: str = "http://127.0.0.1:11434/v1"
    llm_timeout_seconds: int = 120
    llm_max_retries: int = 2
    ecourtsindia_api_key: str | None = None
    ecourtsindia_base_url: str = "https://webapi.ecourtsindia.com"
    ecourtsindia_enabled: bool = False
    ecourtsindia_timeout_seconds: int = 15
    ecourtsindia_max_retries: int = 3
    localai_base_url: str = "http://localhost:8080"
    localai_api_key: str | None = None
    localai_model: str | None = None
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    cookie_http_only: bool = True
    cookie_name: str = "refresh_token"

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value.startswith("postgresql+asyncpg://"):
            raise ValueError(
                "DATABASE_URL must use postgresql+asyncpg:// and cannot use SQLite"
            )
        return value


neo4j_uri: str = "bolt://127.0.0.1:7687"
neo4j_username: str = "neo4j"
neo4j_password: str = ""
neo4j_database: str = "neo4j"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]

