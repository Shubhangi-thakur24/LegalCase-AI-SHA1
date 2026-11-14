"""Configuration for the eCourtsIndia Partner API provider.

The provider owns its own configuration surface. Values are read from
the process environment first and from the project ``.env`` file
second, which is the same order the rest of the backend uses.

The provider is disabled by default and must be explicitly enabled.
Three names have been used for the API key over the life of this
project. ``ECOURTSINDIA_API_KEY`` is the canonical name; the two older
names are accepted as aliases so an existing local configuration keeps
working.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict

from backend.ecourts.errors import (
    ECourtsNotConfigured,
    ECourtsProviderDisabled,
)

ROOT_DIR = Path(__file__).resolve().parents[2]

SEARCH_PATH = "/api/partner/search"
CAPABILITIES_PATH = "/api/partner/search/capabilities"
LEGISLATION_PATH = "/api/partner/acts/search"
CASE_PATH = "/api/partner/case/{cnr}"
PROVISIONS_PATH = "/api/partner/case/{cnr}/provisions"
ORDER_PATH = "/api/partner/case/{cnr}/order/{filename}"
ORDER_MARKDOWN_PATH = "/api/partner/case/{cnr}/order-md/{filename}"
ACT_SECTION_PATH = "/api/partner/acts/{key}/sections/{number}"
ACT_RESOLVE_PATH = "/api/partner/acts/resolve"
ACTS_STATUS_PATH = "/api/partner/acts/status"

VERIFIED_ENDPOINTS = (
    SEARCH_PATH,
    CAPABILITIES_PATH,
    LEGISLATION_PATH,
    CASE_PATH,
    PROVISIONS_PATH,
    ORDER_PATH,
    ORDER_MARKDOWN_PATH,
    ACT_SECTION_PATH,
    ACT_RESOLVE_PATH,
    ACTS_STATUS_PATH,
)

API_KEY_ALIASES = ("ECOURT_WEBAPI_KEY", "ECOURTS_API_KEY")

_ENV_KEYS = (
    "ECOURTSINDIA_API_KEY",
    "ECOURTSINDIA_BASE_URL",
    "ECOURTSINDIA_ENABLED",
    "ECOURTSINDIA_TIMEOUT_SECONDS",
    "ECOURTSINDIA_MAX_RETRIES",
    "ECOURTSINDIA_MAX_PAGE_SIZE",
    "ECOURTSINDIA_MAX_RESULTS",
    "ECOURTSINDIA_CACHE_TTL_SECONDS",
    "ECOURTSINDIA_ALLOWED_CONTENT_TYPES",
    "ECOURT_WEBAPI_KEY",
    "ECOURTS_API_KEY",
)


class _ProviderEnvReader(BaseSettings):
    """Read the provider values from the environment and the ``.env`` file."""

    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", ROOT_DIR / "backend" / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ECOURTSINDIA_API_KEY: Optional[str] = None
    ECOURTSINDIA_BASE_URL: Optional[str] = None
    ECOURTSINDIA_ENABLED: Optional[str] = None
    ECOURTSINDIA_TIMEOUT_SECONDS: Optional[str] = None
    ECOURTSINDIA_MAX_RETRIES: Optional[str] = None
    ECOURTSINDIA_MAX_PAGE_SIZE: Optional[str] = None
    ECOURTSINDIA_MAX_RESULTS: Optional[str] = None
    ECOURTSINDIA_CACHE_TTL_SECONDS: Optional[str] = None
    ECOURTSINDIA_ALLOWED_CONTENT_TYPES: Optional[str] = None
    ECOURT_WEBAPI_KEY: Optional[str] = None
    ECOURTS_API_KEY: Optional[str] = None


class ECourtsProviderConfig:
    """Validated configuration for the eCourtsIndia Partner API."""

    def __init__(self, env: Optional[Mapping[str, str]] = None) -> None:
        env = env if env is not None else effective_env()

        self.api_key: Optional[str] = _first_value(
            env, ("ECOURTSINDIA_API_KEY",) + API_KEY_ALIASES
        )
        self.base_url: str = (
            _first_value(env, ("ECOURTSINDIA_BASE_URL",))
            or "https://webapi.ecourtsindia.com"
        ).rstrip("/")
        self.enabled: bool = _str_to_bool(
            _first_value(env, ("ECOURTSINDIA_ENABLED",)) or "false"
        )
        self.timeout_seconds: float = _float_env(
            env, "ECOURTSINDIA_TIMEOUT_SECONDS", 20.0, minimum=1.0
        )
        self.max_retries: int = _int_env(
            env, "ECOURTSINDIA_MAX_RETRIES", 2, minimum=0
        )
        self.max_page_size: int = _int_env(
            env, "ECOURTSINDIA_MAX_PAGE_SIZE", 10, minimum=1
        )
        self.max_results: int = _int_env(
            env, "ECOURTSINDIA_MAX_RESULTS", 50, minimum=1
        )
        self.cache_ttl_seconds: float = _float_env(
            env, "ECOURTSINDIA_CACHE_TTL_SECONDS", 300.0, minimum=0.0
        )
        self.allowed_content_types: tuple[str, ...] = tuple(
            t.strip().lower()
            for t in (
                env.get(
                    "ECOURTSINDIA_ALLOWED_CONTENT_TYPES",
                    "application/json, application/pdf, text/plain",
                )
                .split(",")
            )
            if t.strip()
        ) or ("application/json",)

    @property
    def is_configured(self) -> bool:
        """True when an API key has been supplied."""
        return bool(self.api_key)

    @property
    def is_available(self) -> bool:
        """True when the provider can be used at runtime."""
        return self.enabled and self.is_configured

    @property
    def host(self) -> str:
        """Return the host of the provider, without the key or the path."""
        return self.base_url.split("://", 1)[-1].split("/", 1)[0]

    def require_available(self) -> None:
        """Raise a descriptive error when the provider is not usable."""
        if not self.enabled:
            raise ECourtsProviderDisabled(
                "eCourtsIndia provider is disabled. "
                "Set ECOURTSINDIA_ENABLED=true to enable it."
            )
        if not self.is_configured:
            raise ECourtsNotConfigured(
                "eCourtsIndia API key is not configured. "
                "Set ECOURTSINDIA_API_KEY to a valid key."
            )

    def validate_search_params(
        self,
        *,
        query: str,
        page_size: int,
        page_number: int = 1,
    ) -> tuple[str, int, int]:
        """Validate and normalize search parameters."""
        if not isinstance(query, str):
            raise ValueError("query must be a string")
        query = query.strip()
        if not query:
            raise ValueError("search query must not be empty")
        if len(query) > 500:
            raise ValueError("search query must not exceed 500 characters")

        if isinstance(page_size, bool) or not isinstance(page_size, int):
            raise ValueError("page_size must be an integer")
        if page_size < 1:
            raise ValueError("page_size must be at least 1")
        if page_size > self.max_page_size:
            raise ValueError(
                f"page_size must not exceed {self.max_page_size}"
            )

        if isinstance(page_number, bool) or not isinstance(page_number, int):
            raise ValueError("page_number must be an integer")
        if page_number < 1:
            raise ValueError("page_number must be at least 1")

        return query, page_size, page_number


def effective_env() -> dict[str, str]:
    """Return the environment the provider configuration is read from.

    The process environment wins over the project ``.env`` file.
    """

    reader = _ProviderEnvReader()

    values: dict[str, str] = {}

    for key in _ENV_KEYS:
        value = getattr(reader, key, None)

        if isinstance(value, str) and value.strip():
            values[key] = value.strip()

    for key in _ENV_KEYS:
        override = os.environ.get(key)

        if isinstance(override, str) and override.strip():
            values[key] = override.strip()

    return values


def _first_value(env: Mapping[str, str], keys: tuple[str, ...]) -> Optional[str]:
    """Return the first non-empty value of the given keys."""

    for key in keys:
        value = env.get(key)

        if isinstance(value, str) and value.strip():
            return value.strip()

    return None


def _str_to_bool(value: Optional[str]) -> bool:
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _float_env(
    env: Mapping[str, str],
    key: str,
    default: float,
    *,
    minimum: Optional[float] = None,
) -> float:
    raw = env.get(key)
    if raw is None or not str(raw).strip():
        return default
    try:
        result = float(raw)
    except (TypeError, ValueError):
        return default
    if minimum is not None and result < minimum:
        return default
    return result


def _int_env(
    env: Mapping[str, str],
    key: str,
    default: int,
    *,
    minimum: Optional[int] = None,
) -> int:
    raw = env.get(key)
    if raw is None or not str(raw).strip():
        return default
    try:
        result = int(float(raw))
    except (TypeError, ValueError):
        return default
    if minimum is not None and result < minimum:
        return default
    return result


_cached_config: Optional[ECourtsProviderConfig] = None


def get_ecourts_config() -> ECourtsProviderConfig:
    """Return a cached provider configuration instance."""
    global _cached_config
    if _cached_config is None:
        _cached_config = ECourtsProviderConfig()
    return _cached_config


def reset_ecourts_config() -> None:
    """Drop the cached configuration so the next read re-resolves it."""

    global _cached_config
    _cached_config = None


__all__ = [
    "ACT_RESOLVE_PATH",
    "ACT_SECTION_PATH",
    "ACTS_STATUS_PATH",
    "API_KEY_ALIASES",
    "CAPABILITIES_PATH",
    "CASE_PATH",
    "ECourtsProviderConfig",
    "LEGISLATION_PATH",
    "ORDER_MARKDOWN_PATH",
    "ORDER_PATH",
    "PROVISIONS_PATH",
    "SEARCH_PATH",
    "VERIFIED_ENDPOINTS",
    "effective_env",
    "get_ecourts_config",
    "reset_ecourts_config",
]
