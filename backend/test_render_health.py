from fastapi.testclient import TestClient

from backend.main import app


def test_root_health_probe_supports_get_and_head() -> None:
    client = TestClient(app, raise_server_exceptions=False)

    assert client.get("/").status_code == 200
    assert client.head("/").status_code == 200
