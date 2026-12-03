import pytest
import time
import asyncio
from backend.knowledge_graph.connection import (
    verify_neo4j_connection,
    is_neo4j_available,
    reset_circuit_breaker,
)

@pytest.mark.asyncio
async def test_circuit_breaker_fast_fail_on_unresolvable_dns(monkeypatch):
    """Verify unresolvable DNS fails within 1000ms and trips circuit breaker."""
    from backend.core.config import get_settings

    monkeypatch.setenv("NEO4J_ENABLED", "true")
    monkeypatch.setenv("NEO4J_URI", "neo4j+s://unresolvable-host-xyz.invalid:7687")
    monkeypatch.setenv("NEO4J_PASSWORD", "test-password")
    get_settings.cache_clear()
    try:
        reset_circuit_breaker()
        start = time.perf_counter()
        status = await verify_neo4j_connection(force_check=True)
        duration = time.perf_counter() - start

        assert duration < 1.0  # Must never hang for 5s+
        assert status.get("connected") is False
        assert is_neo4j_available() is False
    finally:
        for key in ("NEO4J_ENABLED", "NEO4J_URI", "NEO4J_PASSWORD"):
            monkeypatch.delenv(key, raising=False)
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_circuit_breaker_instant_cached_response(monkeypatch):
    """Verify tripped circuit breaker returns immediately with 0ms penalty."""
    from backend.core.config import get_settings

    monkeypatch.setenv("NEO4J_ENABLED", "true")
    monkeypatch.setenv("NEO4J_URI", "neo4j+s://unresolvable-host-xyz.invalid:7687")
    monkeypatch.setenv("NEO4J_PASSWORD", "test-password")
    get_settings.cache_clear()
    try:
        reset_circuit_breaker()
        status = await verify_neo4j_connection(force_check=True)
        assert status.get("connected") is False
        assert is_neo4j_available() is False

        start = time.perf_counter()
        status = await verify_neo4j_connection()
        duration = time.perf_counter() - start
        assert duration < 0.05  # Instant return
        assert status.get("connected") is False
    finally:
        for key in ("NEO4J_ENABLED", "NEO4J_URI", "NEO4J_PASSWORD"):
            monkeypatch.delenv(key, raising=False)
        get_settings.cache_clear()
