"""Neo4j graph database async connection with DNS fail-fast circuit breaker."""

from __future__ import annotations

import asyncio
import logging
import os
import socket
import time
from typing import TYPE_CHECKING, Any, Optional, cast
from urllib.parse import urlparse

if TYPE_CHECKING:
    from neo4j import AsyncDriver
else:
    AsyncDriver = Any

from backend.core.config import get_settings

logger = logging.getLogger(__name__)

_driver: Optional[AsyncDriver] = None
_CIRCUIT_TRIPPED_UNTIL: float = 0.0
_CIRCUIT_REASON: str = "Neo4j is unconfigured or offline."
_AUTH_LOGGED: bool = False


def _resolve_neo4j_config() -> dict[str, Any]:
    """Resolve Neo4j settings from Pydantic settings with os.environ fallback."""
    settings: Any = None
    try:
        settings = cast(Any, get_settings())
    except Exception:
        settings = None

    env_enabled = os.getenv("NEO4J_ENABLED")
    if env_enabled is not None:
        enabled = env_enabled.strip().lower() not in {"0", "false", "no", "off"}
    else:
        enabled = bool(getattr(settings, "neo4j_enabled", False))

    uri = (
        getattr(settings, "neo4j_uri", None)
        or os.getenv("NEO4J_URI")
        or ""
    ).strip()

    username = (
        getattr(settings, "neo4j_username", None)
        or os.getenv("NEO4J_USERNAME")
        or os.getenv("NEO4J_USER")
        or "neo4j"
    ).strip()

    password = (
        getattr(settings, "neo4j_auth_token", None)
        or getattr(settings, "neo4j_password", None)
        or os.getenv("NEO4J_AUTH_TOKEN")
        or os.getenv("NEO4J_PASSWORD")
        or ""
    ).strip()

    database = (
        getattr(settings, "neo4j_database", None)
        or os.getenv("NEO4J_DATABASE")
        or "neo4j"
    ).strip()

    raw_timeout = (
        getattr(settings, "neo4j_connection_timeout_seconds", None)
        or os.getenv("NEO4J_CONNECTION_TIMEOUT_SECONDS")
        or 15.0
    )
    try:
        timeout = float(raw_timeout)
    except (TypeError, ValueError):
        timeout = 15.0

    return {
        "enabled": enabled,
        "uri": uri,
        "username": username,
        "password": password,
        "database": database,
        "timeout": timeout,
    }


def is_neo4j_available() -> bool:
    """Return whether Neo4j is enabled and circuit breaker is currently closed (healthy)."""
    cfg = _resolve_neo4j_config()
    if not cfg["enabled"] or not cfg["uri"] or not cfg["password"]:
        return False
    return time.time() >= _CIRCUIT_TRIPPED_UNTIL


def reset_circuit_breaker() -> None:
    """Reset the circuit breaker to force an active probe on next call."""
    global _CIRCUIT_TRIPPED_UNTIL, _CIRCUIT_REASON, _AUTH_LOGGED
    _CIRCUIT_TRIPPED_UNTIL = 0.0
    _CIRCUIT_REASON = "Neo4j circuit breaker reset."
    _AUTH_LOGGED = False


def _extract_host_port(uri: str) -> tuple[str, int]:
    """Extract (host, port) from bolt://, neo4j://, or neo4j+s:// URI."""
    try:
        parsed = urlparse(uri)
        host = parsed.hostname or uri.split("://")[-1].split(":")[0]
        port = parsed.port or 7687
        return host, port
    except Exception:
        return uri.split("://")[-1].split(":")[0], 7687


def get_neo4j_driver() -> Optional[AsyncDriver]:
    """Create or return the process-wide async Neo4j driver.

    Fails fast with None in 0ms if disabled, unconfigured, or circuit breaker is tripped.
    """
    global _driver
    if not is_neo4j_available():
        return None

    if _driver is not None:
        return _driver

    cfg = _resolve_neo4j_config()
    if not cfg["enabled"] or not cfg["uri"] or not cfg["username"] or not cfg["password"]:
        return None

    try:
        from neo4j import AsyncGraphDatabase, basic_auth

        _driver = AsyncGraphDatabase.driver(
            cfg["uri"],
            auth=basic_auth(cfg["username"], cfg["password"]),
            max_connection_pool_size=10,
            connection_timeout=cfg["timeout"],
            max_connection_lifetime=3600,
        )
        return _driver
    except Exception as exc:
        logger.debug("Failed to construct Neo4j driver: %s", exc)
        return None


async def verify_neo4j_connection(force_check: bool = False) -> dict[str, Any]:
    """Check Neo4j connectivity with DNS fail-fast and circuit breaker."""
    global _CIRCUIT_TRIPPED_UNTIL, _CIRCUIT_REASON, _AUTH_LOGGED

    cfg = _resolve_neo4j_config()

    if not cfg["enabled"]:
        return {
            "connected": False,
            "reason": "Neo4j is disabled; local in-memory knowledge graph active (verified landmark cases only).",
        }

    if not cfg["uri"] or not cfg["username"] or not cfg["password"]:
        return {
            "connected": False,
            "reason": "Neo4j is not fully configured (missing URI, username, or password).",
        }

    # Config was resolved above; checking the public helper here would resolve
    # settings a second time on every cached failure.
    if not force_check and time.time() < _CIRCUIT_TRIPPED_UNTIL:
        return {
            "connected": False,
            "reason": _CIRCUIT_REASON,
        }

    timeout = cfg["timeout"]
    host, port = _extract_host_port(cfg["uri"])

    try:
        loop = asyncio.get_running_loop()
        await asyncio.wait_for(
            loop.getaddrinfo(host, port, family=socket.AF_UNSPEC, type=socket.SOCK_STREAM),
            timeout=min(0.8, timeout),
        )
    except (socket.gaierror, asyncio.TimeoutError, OSError) as dns_err:
        _CIRCUIT_TRIPPED_UNTIL = time.time() + 60.0
        _CIRCUIT_REASON = f"Neo4j host '{host}' DNS unresolvable or unreachable ({dns_err})."
        logger.debug(_CIRCUIT_REASON)
        return {
            "connected": False,
            "reason": _CIRCUIT_REASON,
        }

    try:
        driver = get_neo4j_driver()
        if driver is None:
            return {
                "connected": False,
                "reason": "Neo4j driver could not be created.",
            }

        await asyncio.wait_for(driver.verify_connectivity(), timeout=timeout)
        async with driver.session(database=cfg["database"]) as session:
            result = await asyncio.wait_for(
                session.run("RETURN 1 AS connected, datetime() AS checked_at"),
                timeout=timeout,
            )
            record = await result.single()

        if record is None or record["connected"] != 1:
            _CIRCUIT_TRIPPED_UNTIL = time.time() + 60.0
            _CIRCUIT_REASON = "Neo4j returned invalid connectivity result."
            return {
                "connected": False,
                "reason": _CIRCUIT_REASON,
            }

        checked_at = record["checked_at"]
        _CIRCUIT_TRIPPED_UNTIL = 0.0
        _AUTH_LOGGED = False
        return {
            "connected": True,
            "checked_at": checked_at.iso_format() if hasattr(checked_at, "iso_format") else str(checked_at),
        }
    except Exception as exc:
        err_code = getattr(exc, "code", None) or ""
        safe_msg = _safe_error_message(exc)
        if "Unauthorized" in err_code or "Unauthorized" in safe_msg or exc.__class__.__name__ == "AuthError":
            _CIRCUIT_TRIPPED_UNTIL = time.time() + 300.0
            _CIRCUIT_REASON = (
                f"Neo4j authentication failed for user '{cfg['username']}' at '{host}'; "
                "verify NEO4J_USERNAME/NEO4J_PASSWORD in .env."
            )
            if not _AUTH_LOGGED:
                logger.warning(_CIRCUIT_REASON)
                _AUTH_LOGGED = True
            await close_neo4j_driver()
            return {
                "connected": False,
                "neo4j_code": err_code or "Neo.ClientError.Security.Unauthorized",
                "reason": _CIRCUIT_REASON,
            }

        _CIRCUIT_TRIPPED_UNTIL = time.time() + 60.0
        _CIRCUIT_REASON = safe_msg
        return {
            "connected": False,
            "reason": _CIRCUIT_REASON,
        }


def _safe_error_message(exc: Exception) -> str:
    """Return a bounded error message without connection strings or secrets."""
    message = str(exc).replace("\n", " ").strip()
    if "@" in message:
        message = message.split("@", maxsplit=1)[-1]
    return message[:200] or exc.__class__.__name__


async def close_neo4j_driver() -> None:
    """Safely shut down the process-wide Neo4j driver."""
    global _driver
    if _driver is not None:
        try:
            await _driver.close()
        except Exception:
            pass
        finally:
            _driver = None
