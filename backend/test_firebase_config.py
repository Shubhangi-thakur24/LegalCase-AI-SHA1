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


def test_firebase_admin_initializes_from_client_email_and_private_key(monkeypatch):
    from backend.core import firebase_admin as fb_admin

    captured: dict = {}
    monkeypatch.setattr(fb_admin, "_app", None)
    monkeypatch.setattr(
        fb_admin,
        "get_settings",
        lambda: SimpleNamespace(
            firebase_admin_credentials_path=None,
            firebase_admin_project_id=None,
            firebase_project_id="my-proj-id",
            firebase_client_email="firebase-adminsdk@my-proj-id.iam.gserviceaccount.com",
            firebase_private_key="-----BEGIN PRIVATE KEY-----\\nabc\\n-----END PRIVATE KEY-----\\n",
            environment="production",
        ),
    )
    def _fake_cert(info):
        captured["cert"] = info
        return "CRED"

    def _fake_init(cred, opts=None):
        captured["init"] = (cred, opts)
        return "APP"

    monkeypatch.setattr(fb_admin.credentials, "Certificate", _fake_cert)
    monkeypatch.setattr(fb_admin.firebase_admin, "initialize_app", _fake_init)

    fb_admin.initialize_firebase_admin()
    assert captured["cert"]["project_id"] == "my-proj-id"
    assert "\n" in captured["cert"]["private_key"]
    assert captured["init"] == ("CRED", {"projectId": "my-proj-id"})
    fb_admin._app = None


def test_auth_email_and_firebase_flows_end_to_end(tmp_path, monkeypatch):
    from sqlalchemy.dialects.postgresql import JSONB
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from sqlalchemy.ext.compiler import compiles
    from backend.core import auth_tokens
    from backend.database.base import Base
    from backend.database.models import PhoneVerification, RefreshSession, User
    from backend.database.session import get_db

    auth_tokens.reset_token_store_for_tests()
    auth_tokens.set_redis_client_for_tests(auth_tokens._fallback_store)

    @compiles(JSONB, "sqlite")
    def _compile_jsonb_sqlite(_type, _compiler, **_kw):
        return "JSON"

    db_file = tmp_path / "auth_e2e.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def _init_db():
        async with engine.begin() as conn:
            await conn.run_sync(
                lambda sync_conn: Base.metadata.create_all(
                    sync_conn,
                    tables=[User.__table__, RefreshSession.__table__, PhoneVerification.__table__],
                )
            )

    asyncio.run(_init_db())

    async def _override_db():
        async with session_factory() as session:
            yield session

    captured_codes: list[str] = []

    async def _fake_send_verif(recipient: str, code: str, token: str):
        captured_codes.append(token)

    monkeypatch.setattr(auth_api, "send_verification_email", _fake_send_verif)
    monkeypatch.setattr(
        auth_api,
        "verify_firebase_id_token",
        lambda _tok: {
            "firebase_uid": "fb-uid-123",
            "email": "google.user@example.com",
            "email_verified": True,
            "name": "Google User",
            "provider": "google.com",
        },
    )
    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        pw = "Strong#Pass2026!"
        reg = client.post("/api/v1/auth/register", json={"email": "lawyer@example.com", "password": pw, "full_name": "Advocate Test"})
        assert reg.status_code == 201, reg.text
        dup = client.post("/api/v1/auth/register", json={"email": "lawyer@example.com", "password": pw, "full_name": "Advocate Test"})
        assert dup.status_code == 409

        unverified = client.post("/api/v1/auth/login", json={"email": "lawyer@example.com", "password": pw})
        assert unverified.status_code == 403

        ver = client.post("/api/v1/auth/verify-email", json={"token": captured_codes[0]})
        assert ver.status_code == 200

        bad_pw = client.post("/api/v1/auth/login", json={"email": "lawyer@example.com", "password": "Wrong#Pass2026!"})
        assert bad_pw.status_code == 401

        login = client.post("/api/v1/auth/login", json={"email": "lawyer@example.com", "password": pw})
        assert login.status_code == 200
        token = login.json()["access_token"]
        me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200 and me.json()["email"] == "lawyer@example.com"

        csrf = client.cookies.get("csrf_token") or ""
        ref = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf, "Origin": "http://localhost:5173"})
        assert ref.status_code == 200 and ref.json()["access_token"]

        csrf2 = client.cookies.get("csrf_token") or csrf
        lo = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf2, "Origin": "http://localhost:5173"})
        assert lo.status_code == 204

        fb = client.post("/api/v1/auth/firebase-login", json={"id_token": "valid-google-token", "mode": "register"})
        assert fb.status_code == 200
        assert fb.json()["user"]["email"] == "google.user@example.com"
        assert fb.json()["user"]["is_new_user"] is True

        fb_again = client.post("/api/v1/auth/firebase-login", json={"id_token": "valid-google-token", "mode": "login"})
        assert fb_again.status_code == 200
        assert fb_again.json()["user"]["is_new_user"] is False
    finally:
        app.dependency_overrides.clear()
        auth_tokens.set_redis_client_for_tests(None)
        auth_tokens.reset_token_store_for_tests()
        asyncio.run(engine.dispose())



