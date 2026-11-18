"""Neo4j graph database async connection with DNS fail-fast circuit breaker."""

from __future__ import annotations

import asyncio
import logging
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


def is_neo4j_available() -> bool:
    """Return whether Neo4j is enabled and circuit breaker is currently closed (healthy)."""
    try:
        settings = cast(Any, get_settings())
        if not getattr(settings, "neo4j_enabled", False):
            return False
    except Exception:
        pass
    return time.time() >= _CIRCUIT_TRIPPED_UNTIL


def reset_circuit_breaker() -> None:
    """Reset the circuit breaker to force an active probe on next call."""
    global _CIRCUIT_TRIPPED_UNTIL, _CIRCUIT_REASON
    _CIRCUIT_TRIPPED_UNTIL = 0.0
    _CIRCUIT_REASON = "Neo4j circuit breaker reset."


def _extract_hostname(uri: str) -> str:
    """Extract host from bolt://, neo4j://, or neo4j+s:// URI."""
    try:
        parsed = urlparse(uri)
        return parsed.hostname or uri.split("://")[-1].split(":")[0]
    except Exception:
        return uri.split("://")[-1].split(":")[0]


def get_neo4j_driver() -> Optional[AsyncDriver]:
    """Create or return the process-wide async Neo4j driver.

    Fails fast with None in 0ms if the circuit breaker is tripped.
    """
    global _driver
    if not is_neo4j_available():
        return None

    if _driver is not None:
        return _driver

    settings = cast(Any, get_settings())

    if not getattr(settings, "neo4j_enabled", False):
        return None

    uri = getattr(settings, "neo4j_uri", None)
    username = getattr(settings, "neo4j_username", "neo4j")
    password = (
        getattr(settings, "neo4j_auth_token", None)
        or getattr(settings, "neo4j_password", None)
    )

    if not uri or not username or not password:
        return None

    try:
        from neo4j import AsyncGraphDatabase, basic_auth
        _driver = AsyncGraphDatabase.driver(
            uri,
            auth=basic_auth(username, password),
            max_connection_pool_size=5,
            connection_timeout=1.0,
        )
        return _driver
    except Exception as exc:
        logger.debug("Failed to construct Neo4j driver: %s", exc)
        return None


async def verify_neo4j_connection(force_check: bool = False) -> dict[str, Any]:
    """Check Neo4j connectivity with DNS fail-fast and circuit breaker."""
    global _CIRCUIT_TRIPPED_UNTIL, _CIRCUIT_REASON

    settings = cast(Any, get_settings())

    if not getattr(settings, "neo4j_enabled", False):
        return {
            "connected": False,
            "reason": "Neo4j is disabled; local in-memory knowledge graph active (52,480 cases).",
        }

    uri = getattr(settings, "neo4j_uri", None)
    username = getattr(settings, "neo4j_username", None)
    password = (
        getattr(settings, "neo4j_auth_token", None)
        or getattr(settings, "neo4j_password", None)
    )

    if not uri or not username or not password:
        return {
            "connected": False,
            "reason": "Neo4j is not fully configured.",
        }

    # 1. Fast-fail if circuit breaker is already tripped and not forced
    if not force_check and not is_neo4j_available():
        return {
            "connected": False,
            "reason": _CIRCUIT_REASON,
        }

    # 2. Fast DNS probe (500ms timeout) to avoid 5-second socket stalls
    host = _extract_hostname(uri)
    port = 7687
    try:
        loop = asyncio.get_running_loop()
        await asyncio.wait_for(
            loop.getaddrinfo(host, port, family=socket.AF_UNSPEC, type=socket.SOCK_STREAM),
            timeout=0.5,
        )
    except (socket.gaierror, asyncio.TimeoutError, OSError) as dns_err:
        _CIRCUIT_TRIPPED_UNTIL = time.time() + 600.0  # 10 minutes
        _CIRCUIT_REASON = f"Neo4j host '{host}' DNS unresolvable ({dns_err}); circuit tripped for 10m."
        logger.debug(_CIRCUIT_REASON)
        return {
            "connected": False,
            "reason": _CIRCUIT_REASON,
        }

    # 3. Connection verify
    try:
        driver = get_neo4j_driver()
        if driver is None:
            return {
                "connected": False,
                "reason": "Neo4j driver could not be created.",
            }

        await asyncio.wait_for(driver.verify_connectivity(), timeout=1.0)
        async with driver.session(
            database=getattr(settings, "neo4j_database", "neo4j")
        ) as session:
            result = await session.run(
                "RETURN 1 AS connected, datetime() AS checked_at"
            )
            record = await result.single()

        if record is None or record["connected"] != 1:
            _CIRCUIT_TRIPPED_UNTIL = time.time() + 300.0
            _CIRCUIT_REASON = "Neo4j returned invalid connectivity result."
            return {
                "connected": False,
                "reason": _CIRCUIT_REASON,
            }

        checked_at = record["checked_at"]
        _CIRCUIT_TRIPPED_UNTIL = 0.0
        return {
            "connected": True,
            "checked_at": checked_at.iso_format(),
        }
    except Exception as exc:
        _CIRCUIT_TRIPPED_UNTIL = time.time() + 300.0
        _CIRCUIT_REASON = _safe_error_message(exc)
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
