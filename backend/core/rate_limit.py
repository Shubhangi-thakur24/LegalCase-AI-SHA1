"""Shared SlowAPI rate limiter configured from application settings."""

from __future__ import annotations

import ipaddress
import os
from functools import lru_cache

from slowapi import Limiter
from slowapi.util import get_remote_address

from backend.core.config import get_settings

_settings = get_settings()

_env = str(getattr(_settings, "environment", "") or os.environ.get("ENVIRONMENT", "")).strip().lower()
_is_testing = _env == "testing"
_is_production = _env == "production"

_storage_uri = "memory://" if _is_testing else _settings.redis_url


@lru_cache(maxsize=1)
def _trusted_networks() -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    """Parse TRUSTED_PROXIES CIDR/IP list from settings."""
    raw = getattr(_settings, "trusted_proxies", "") or ""
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for entry in raw.split(","):
        candidate = entry.strip()
        if not candidate:
            continue
        try:
            networks.append(ipaddress.ip_network(candidate, strict=False))
        except ValueError:
            continue
    return tuple(networks)


def _is_trusted_proxy(ip_str: str | None) -> bool:
    """Return True if ip_str belongs to a configured trusted proxy network."""
    if not ip_str:
        return False
    try:
        addr = ipaddress.ip_address(ip_str.strip())
    except ValueError:
        return False
    return any(addr in net for net in _trusted_networks())


def get_client_rate_limit_key(request) -> str:
    """Extract authenticated user ID or right-most untrusted client IP behind trusted proxies."""
    user = getattr(getattr(request, "state", None), "user", None)
    if user and getattr(user, "id", None):
        return f"user:{user.id}"

    user_id = getattr(getattr(request, "state", None), "user_id", None)
    if user_id:
        return f"user:{user_id}"

    peer_ip = get_remote_address(request)
    if not _is_trusted_proxy(peer_ip):
        return peer_ip or "unknown"

    forwarded_for = getattr(request, "headers", {}).get("x-forwarded-for") or ""
    if forwarded_for:
        hops = [hop.strip() for hop in forwarded_for.split(",") if hop.strip()]
        for hop in reversed(hops):
            if not _is_trusted_proxy(hop):
                return hop

    return peer_ip or "unknown"


limiter = Limiter(
    key_func=get_client_rate_limit_key,
    storage_uri=_storage_uri,
    storage_options={"socket_connect_timeout": 1.0, "socket_timeout": 1.5},
    in_memory_fallback_enabled=not _is_production,
    enabled=not _is_testing,
    default_limits=[f"{_settings.rate_limit_per_minute}/minute"],
)