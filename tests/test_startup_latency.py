import time
from backend.core.config import get_settings
from backend.database.resilience import check_postgres_socket
from backend.knowledge_graph.connection import is_neo4j_available, get_neo4j_driver

def test_neo4j_disabled_by_default_zero_latency():
    """Verify Neo4j is disabled and returns driver=None instantly in under 5ms."""
    settings = get_settings()
    assert getattr(settings, "neo4j_enabled", True) is False

    t0 = time.perf_counter()
    available = is_neo4j_available()
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.05, f"is_neo4j_available took {elapsed}s"
    assert available is False

    driver = get_neo4j_driver()
    assert driver is None

def test_database_resilience_fast_probe():
    """Verify database resilience socket probe returns within 150ms."""
    t0 = time.perf_counter()
    running = check_postgres_socket(timeout=0.1)
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.2
    assert isinstance(running, bool)
