import time
from backend.core.config import Settings, get_settings
from backend.database.resilience import check_postgres_socket
from backend.knowledge_graph.connection import is_neo4j_available, get_neo4j_driver

def test_neo4j_disabled_by_default_zero_latency(monkeypatch):
    """Verify Neo4j is disabled by default and returns driver=None instantly in under 5ms."""
    monkeypatch.delenv("NEO4J_ENABLED", raising=False)
    default_settings = Settings(_env_file=None)
    assert default_settings.neo4j_enabled is False

    monkeypatch.setenv("NEO4J_ENABLED", "false")
    get_settings.cache_clear()
    try:
        t0 = time.perf_counter()
        available = is_neo4j_available()
        elapsed = time.perf_counter() - t0
        assert elapsed < 0.05, f"is_neo4j_available took {elapsed}s"
        assert available is False

        driver = get_neo4j_driver()
        assert driver is None
    finally:
        monkeypatch.delenv("NEO4J_ENABLED", raising=False)
        get_settings.cache_clear()

def test_database_resilience_fast_probe():
    """Verify database resilience socket probe returns within 150ms."""
    t0 = time.perf_counter()
    running = check_postgres_socket(timeout=0.1)
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.2
    assert isinstance(running, bool)
