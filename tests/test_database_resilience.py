import pytest
from backend.database.resilience import check_postgres_socket, ensure_database_running

def test_check_postgres_socket_invalid_port():
    """Socket check fails fast within timeout for unused port."""
    is_open = check_postgres_socket(host="127.0.0.1", port=59999, timeout=0.1)
    assert is_open is False

def test_ensure_database_running_callable():
    """Ensure database running returns boolean and handles probe gracefully."""
    result = ensure_database_running()
    assert isinstance(result, bool)
