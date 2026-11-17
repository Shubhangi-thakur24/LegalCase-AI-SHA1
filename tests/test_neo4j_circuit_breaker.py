import pytest
import time
import asyncio
from backend.knowledge_graph.connection import (
    verify_neo4j_connection,
    is_neo4j_available,
    reset_circuit_breaker,
)

@pytest.mark.asyncio
async def test_circuit_breaker_fast_fail_on_unresolvable_dns():
    """Verify unresolvable DNS fails within 1000ms and trips circuit breaker."""
    reset_circuit_breaker()
    start = time.perf_counter()
    status = await verify_neo4j_connection(force_check=True)
    duration = time.perf_counter() - start
    
    assert duration < 1.0  # Must never hang for 5s+
    assert status.get("connected") is False
    assert is_neo4j_available() is False

@pytest.mark.asyncio
async def test_circuit_breaker_instant_cached_response():
    """Verify tripped circuit breaker returns immediately with 0ms penalty."""
    start = time.perf_counter()
    status = await verify_neo4j_connection()
    duration = time.perf_counter() - start
    assert duration < 0.05  # Instant return
    assert status.get("connected") is False
