from types import SimpleNamespace
import asyncio

from fastapi.testclient import TestClient

from backend.api import auth as auth_api
from backend.core.config import Settings
from backend.main import app


def test_get_firebase_web_config_unconfigured_and_configured(monkeypatch):
    monkeypatch.setattr(
        auth_api,
        "get_settings",
        lambda: SimpleNamespace(
            firebase_api_key=None,
            firebase_auth_domain=None,
            firebase_project_id=None,
            firebase_admin_project_id=None,
            firebase_storage_bucket=None,
            firebase_messaging_sender_id=None,
            firebase_app_id=None,
            firebase_measurement_id=None,
        ),
    )
    assert asyncio.run(auth_api.get_firebase_web_config()) == {"configured": False, "config": None}

    monkeypatch.setattr(
        auth_api,
        "get_settings",
        lambda: SimpleNamespace(
            firebase_api_key=" test-api-key ",
            firebase_auth_domain=" example.firebaseapp.com ",
            firebase_project_id=None,
            firebase_admin_project_id=" example-proj ",
            firebase_storage_bucket=" example.appspot.com ",
            firebase_messaging_sender_id="123456",
            firebase_app_id="1:123:web:abc",
            firebase_measurement_id=None,
        ),
    )
    res = asyncio.run(auth_api.get_firebase_web_config())
    assert res == {
        "configured": True,
        "config": {
            "apiKey": "test-api-key",
            "authDomain": "example.firebaseapp.com",
            "projectId": "example-proj",
            "storageBucket": "example.appspot.com",
            "messagingSenderId": "123456",
            "appId": "1:123:web:abc",
        },
    }


def test_allowed_cors_origins_normalizes_and_includes_workers_in_production():
    s = Settings(
        _env_file=None,
        environment="production",
        database_url="postgresql+asyncpg://u:p@localhost:5432/db",
        jwt_secret_key="x" * 40,
        document_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        cookie_secure=True,
        auth_delivery_preview_enabled=False,
        cors_origins="https://example.pages.dev/, https://example.pages.dev",
        frontend_base_url="https://app.example.com/",
    )
    assert s.allowed_cors_origins == [
        "https://example.pages.dev",
        "https://app.example.com",
        "https://legalcase-ai.shubhangithakur2404.workers.dev",
    ]


def test_cors_preflight_allows_configured_origin():
    client = TestClient(app)
    resp = client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"

