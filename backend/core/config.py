import base64
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "LegalCase AI"
    environment: str = "development"
    log_level: str = "INFO"
    database_url: str
    test_database_url: str | None = None
    run_migrations: bool = True
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 1
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:5174,http://127.0.0.1:5174,"
        "http://localhost:3000,http://127.0.0.1:3000"
    )
    max_upload_size_mb: int = 20
    max_document_pages: int = 300
    rate_limit_per_minute: int = 60
    redis_url: str = "redis://localhost:6379/0"
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection_name: str = "legal_chunks_e5"
    qdrant_api_key: str | None = None
    # Gemini is primary; KodeKey Claude is its configured remote fallback.
    llm_provider: str = "gemini"
    huggingface_model: str | None = None
    huggingface_api_key: str | None = None
    # Hugging Face Inference Providers OpenAI-compatible API base URL.
    huggingface_base_url: str = "https://router.huggingface.co/v1"
    huggingface_device: str = "cpu"
    huggingface_torch_dtype: str = "auto"
    huggingface_max_new_tokens: int = 1200
    huggingface_temperature: float = 0.1
    huggingface_max_retries: int = 2
    # Local Bharat-Tiny-LLM GGUF configuration.
    bharat_gguf_model_path: str | None = None
    bharat_gguf_n_ctx: int = 3072
    bharat_gguf_n_threads: int = 4
    bharat_gguf_n_batch: int = 32
    llm_model: str | None = None
    llm_api_key: str | None = None
    llm_base_url: str = "http://127.0.0.1:11434/v1"
    llm_timeout_seconds: int = 180
    llm_max_retries: int = 1
    ecourtsindia_api_key: str | None = None
    ecourtsindia_base_url: str = "https://webapi.ecourtsindia.com"
    ecourtsindia_enabled: bool = False
    ecourtsindia_timeout_seconds: int = 15
    ecourtsindia_max_retries: int = 1
    kanoon_api_key: str | None = None
    kanoon_base_url: str = "https://api.indiankanoon.org"
    kanoon_timeout_seconds: int = 30
    elevenlabs_api_key: str | None = None
    elevenlabs_stt_model: str = "scribe_v2"
    elevenlabs_tts_model: str = "eleven_multilingual_v2"
    elevenlabs_voice_lawyer_id: str | None = None
    elevenlabs_voice_judge_id: str | None = None
    elevenlabs_voice_witness_id: str | None = None
    elevenlabs_voice_evaluator_id: str | None = None
    elevenlabs_timeout_seconds: int = 60
    
    stt_provider: str = "auto"
    whisper_api_url: str = "https://router.huggingface.co/hf-inference/models"
    whisper_api_token: str | None = None
    whisper_model_id: str = "openai/whisper-large-v3"
    whisper_timeout_seconds: int = 60
    whisper_max_audio_mb: int = 10
    localai_base_url: str = "http://localhost:8080"
    localai_api_key: str | None = None
    localai_model: str | None = None
    cookie_secure: bool = True
    cookie_samesite: str = "lax"
    cookie_http_only: bool = True
    cookie_name: str = "refresh_token"
    # Firebase Authentication configuration
    firebase_admin_credentials_path: str | None = None
    firebase_admin_project_id: str | None = None
    firebase_client_email: str | None = None
    firebase_private_key: str | None = None
    firebase_api_key: str | None = None
    firebase_auth_domain: str | None = None
    firebase_project_id: str | None = None
    firebase_storage_bucket: str | None = None
    firebase_messaging_sender_id: str | None = None
    firebase_app_id: str | None = None
    firebase_measurement_id: str | None = None
    # Google OAuth / Identity configuration
    google_client_id: str | None = None
    google_project_id: str | None = None
    # Layout-aware bilingual document intelligence (opt-in, disabled by default).
    # No new dependencies are imported at startup; each optional component is
    # lazy-loaded and guarded by its own enabled flag.
    document_intelligence_docling_enabled: bool = False
    docling_model_cache_dir: str | None = None
    # LayoutLMv3: optional, disabled unless a local checkpoint is present. No
    # weights are downloaded automatically.
    layoutlmv3_enabled: bool = False
    layoutlmv3_model_id: str | None = None
    layoutlmv3_cache_dir: str | None = None
    layoutlmv3_max_tokens: int = 512
    # ColPali visual embeddings: disabled by default. The existing Qdrant
    # collection stores single dense vectors, so multi-vector storage would
    # require a schema change and separate approval.
    colpali_enabled: bool = False
    colpali_model_id: str | None = None
    colpali_cache_dir: str | None = None
    colpali_render_dpi: int = 96
    # ROI cropping from verified source-page coordinates.
    roi_enabled: bool = True
    roi_padding_px: int = 6
    roi_max_crops_per_document: int = 200
    # Auth email delivery: preview must remain disabled by default and is
    # forbidden in production.
    auth_delivery_preview_enabled: bool = False
    frontend_base_url: str = "http://localhost:5173"
    claude_base_url: str = "https://api.anthropic.com/v1"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str = "noreply@legalcase.local"
    smtp_use_tls: bool = True
    # Super-admin bootstrap credentials must be supplied through deployment secrets.
    super_admin_email: str | None = None
    super_admin_password: str | None = None
    # Live web research & search connectors configuration
    web_search_enabled: bool = True
    web_search_provider: str = "duckduckgo"
    tavily_api_key: str | None = None
    legal_news_refresh_interval_seconds: int = Field(default=300, ge=30)
    legal_news_scheduler_enabled: bool = True
    legal_news_scheduler_token: str | None = None
    api_metrics_retention_days: int = Field(default=90, ge=1)
    web_search_timeout_seconds: int = 30
    web_search_max_results: int = 10
    web_search_max_retries: int = 1
    web_search_rate_limit_per_minute: int = 30
    web_search_host_allowlist: str = (
        "firecrawl.com,html.firecrawl.com,indiacode.nic.in,main.sci.gov.in,"
        "services.ecourts.gov.in,ecourts.gov.in,indiankanoon.org,duckduckgo.com,html.duckduckgo.com"
    )

    # Database connection pool settings for horizontal scale
    db_pool_size: int = 8
    db_max_overflow: int = 4
    db_pool_timeout: int = 20
    db_pool_recycle: int = 300
    db_pool_mode: str = "session"

    # Distributed Object Storage (S3 / MinIO / Local)
    storage_backend: str = "local"
    document_encryption_key: str | None = None
    document_encryption_key_previous: str | None = None
    s3_endpoint_url: str | None = None
    s3_bucket_name: str = "legalcase-documents"
    s3_region: str = "us-east-1"
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None

    # Distributed Task Queue & Worker Scaling
    queue_enabled: bool = True
    queue_name: str = "legalcase:tasks"
    queue_dlq_name: str = "legalcase:tasks:dlq"
    queue_max_retries: int = 3
    queue_visibility_timeout_seconds: int = 300

    # Redis Multi-Layer Query & Auth Caching
    cache_enabled: bool = True
    cache_default_ttl_seconds: int = 300
    cache_auth_ttl_seconds: int = 300
    cache_case_perm_ttl_seconds: int = 120

    # AI Inference Concurrency Limiting
    llm_concurrency_limit: int = 25

    # Reverse Proxy & Load Balancer Trust
    trusted_proxies: str = "127.0.0.1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not normalized:
            raise ValueError("ENVIRONMENT must not be empty")
        return "production" if normalized == "prod" else normalized

    @field_validator("jwt_algorithm")
    @classmethod
    def validate_jwt_algorithm(cls, value: str) -> str:
        normalized = value.strip().upper()
        allowed = {"HS256", "HS384", "HS512"}
        if normalized not in allowed:
            raise ValueError(
                "JWT_ALGORITHM must be one of: " + ", ".join(sorted(allowed))
            )
        return normalized

    @field_validator("cookie_samesite")
    @classmethod
    def validate_cookie_samesite(cls, value: str) -> str:
        normalized = value.strip().lower()
        allowed = {"lax", "strict", "none"}
        if normalized not in allowed:
            raise ValueError(
                "COOKIE_SAMESITE must be one of: lax, strict, none"
            )
        return normalized

    @field_validator("rate_limit_per_minute")
    @classmethod
    def validate_rate_limit_per_minute(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("RATE_LIMIT_PER_MINUTE must be positive")
        return value

    @field_validator("document_encryption_key", "document_encryption_key_previous")
    @classmethod
    def validate_document_encryption_key(cls, value: str | None) -> str | None:
        if not value:
            return value
        try:
            key = (
                bytes.fromhex(value)
                if len(value) == 64
                else base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
            )
        except (ValueError, TypeError) as exc:
            raise ValueError("Document encryption keys must be base64 or 64-character hex.") from exc
        if len(key) != 32:
            raise ValueError("Document encryption keys must decode to exactly 32 bytes.")
        return value

    @model_validator(mode="after")
    def _validate_production_cookie_security(self) -> "Settings":
        """Fail fast on insecure cookie, JWT, CORS, or preview settings."""
        env = self.environment.strip().lower()
        if self.jwt_access_token_expire_minutes > 15:
            raise ValueError("JWT_ACCESS_TOKEN_EXPIRE_MINUTES cannot exceed 15.")
        if self.jwt_refresh_token_expire_days > 1:
            raise ValueError("JWT_REFRESH_TOKEN_EXPIRE_DAYS cannot exceed 1.")
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("COOKIE_SECURE must be true when COOKIE_SAMESITE=none.")

        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        if "*" in origins:
            raise ValueError(
                "CORS_ORIGINS cannot contain wildcard '*' when credentials are enabled."
            )

        if env == "production":
            if not self.document_encryption_key:
                raise ValueError(
                    "DOCUMENT_ENCRYPTION_KEY must be configured when ENVIRONMENT=production."
                )
            if not self.cookie_secure:
                raise ValueError(
                    "COOKIE_SECURE must be true when ENVIRONMENT=production. "
                    "Production cookies must only be sent over HTTPS. "
                    "Set COOKIE_SECURE=true or keep ENVIRONMENT=development."
                )
            if self.auth_delivery_preview_enabled:
                raise ValueError(
                    "AUTH_DELIVERY_PREVIEW_ENABLED must be false when ENVIRONMENT=production."
                )
            if len(self.jwt_secret_key.strip()) < 32:
                raise ValueError(
                    "JWT_SECRET_KEY must be at least 32 characters when ENVIRONMENT=production."
                )
            if not self.database_url.startswith("postgresql+asyncpg://"):
                raise ValueError(
                    "DATABASE_URL must use postgresql+asyncpg:// when ENVIRONMENT=production."
                )
        return self
    neo4j_enabled: bool = False
    neo4j_uri: str = "bolt://127.0.0.1:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: str = ""
    neo4j_auth_token: str | None = None
    neo4j_database: str = "neo4j"
    neo4j_connection_timeout_seconds: float = 15.0
    kodekey_api_key: str | None = None
    kloudkey_api_key: str | None = None
    kodecloud_api_key: str | None = None
    kodekey_base_url: str = "https://api.ai.kodekloud.com/v1"
    kodekey_model: str | None = "claude-haiku-5-5"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    gemini_live_model: str = "gemini-2.5-flash-native-audio-preview-09-2025"
    gemini_live_voice: str = "Kore"
    gemini_tts_model: str = "gemini-3.8-flash-tts"
    gemini_tts_fallback_model: str = "gemini-2.5-flash-preview-tts"
    supabase_url: str | None = None
    supabase_anon_key: str | None = None
    supabase_publishable_key: str | None = None
    supabase_service_role_key: str | None = None

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / "backend" / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("llm_provider")
    @classmethod
    def validate_llm_provider(cls, value: str) -> str:
        """Reject unknown providers instead of silently falling back to LocalAI."""
        normalized = value.strip().lower()
        supported = {
            "huggingface_api",
            "huggingface",
            "localai",
            "ollama",
            "bharat_gguf",
            "claude",
            "kk_kodekey",
            "kodekey",
            "kodekloud",
            "kloudkey",
            "gemini",
        }
        if normalized not in supported:
            raise ValueError(
                "LLM_PROVIDER must be one of: "
                + ", ".join(sorted(supported))
            )
        return normalized

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        value = value.strip()
        if value.startswith("postgres://"):
            return "postgresql+asyncpg://" + value[len("postgres://"):]
        if value.startswith("postgresql://"):
            return "postgresql+asyncpg://" + value[len("postgresql://"):]
        if value.startswith("postgresql+asyncpg://"):
            return value
        if value.startswith("sqlite+aiosqlite://") or value.startswith("sqlite://"):
            return value
        raise ValueError(
            "DATABASE_URL must use postgresql+asyncpg:// (or sqlite+aiosqlite:// for testing)"
        )


    @property
    def DATABASE_URL(self) -> str:
        return self.database_url

    @property
    def allowed_cors_origins(self) -> list[str]:
        """Normalized explicit origins allowed for CORS and CSRF checks."""
        origins: list[str] = []
        seen: set[str] = set()
        candidates = [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]
        frontend_origin = (self.frontend_base_url or "").strip().rstrip("/")
        if frontend_origin.startswith(("http://", "https://")):
            candidates.append(frontend_origin)
        if self.environment == "production":
            candidates.append("https://legalcase-ai.shubhangithakur2404.workers.dev")
        for candidate in candidates:
            if candidate and candidate not in seen:
                seen.add(candidate)
                origins.append(candidate)
        return origins

@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
