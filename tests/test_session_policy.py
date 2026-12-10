from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import asyncio
import uuid

import jwt
import pytest
from starlette.requests import Request
from starlette.responses import Response

from backend.api import auth
from backend.core import jwt_service, refresh_tokens


def test_refresh_session_expires_after_24_hours_without_rotation(monkeypatch):
    monkeypatch.setattr(refresh_tokens, "get_settings", lambda: SimpleNamespace(jwt_refresh_token_expire_days=1))
    now = datetime.now(timezone.utc)
    assert refresh_tokens.refresh_session_expired(now + timedelta(hours=23), now - timedelta(hours=23), now) is False
    assert refresh_tokens.refresh_session_expired(now + timedelta(hours=1), now - timedelta(days=1), now) is True


def test_legacy_long_lived_access_token_is_rejected_after_new_limit(monkeypatch):
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(jwt_service, "get_settings", lambda: SimpleNamespace(
        jwt_secret_key="unit-test-secret-that-is-not-used-in-production",
        jwt_algorithm="HS256",
        jwt_access_token_expire_minutes=15,
    ))
    token = jwt.encode({
        "sub": "dd0f0a6e-b756-4228-9b17-9f75d6e213aa",
        "role": "USER",
        "type": "access",
        "iat": now - timedelta(hours=1),
        "exp": now + timedelta(days=30),
    }, "unit-test-secret-that-is-not-used-in-production", algorithm="HS256")
    with pytest.raises(jwt.ExpiredSignatureError):
        jwt_service.decode_access_token(token)


def test_logout_revokes_server_session_for_logout_and_account_switch(monkeypatch):
    token = "test-refresh-cookie"
    session = SimpleNamespace(revoked_at=None, family_id=uuid.uuid4())

    class FakeDatabase:
        committed = False

        async def scalar(self, _query):
            return session

        async def commit(self):
            self.committed = True

        async def rollback(self):
            raise AssertionError("rollback should not be needed")

    def no_csrf(_request):
        return None

    monkeypatch.setattr(auth, "get_settings", lambda: SimpleNamespace(cookie_name="refresh_token"))
    monkeypatch.setattr(auth, "validate_csrf", no_csrf)
    monkeypatch.setattr(auth, "clear_refresh_cookie", lambda response: response.delete_cookie("refresh_token"))
    monkeypatch.setattr(auth, "clear_csrf_cookie", lambda response: response.delete_cookie("csrf_token"))
    request = Request({
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": "POST", "scheme": "https", "path": "/logout", "raw_path": b"/logout",
        "query_string": b"", "headers": [(b"cookie", f"refresh_token={token}".encode())],
        "client": ("127.0.0.1", 1234), "server": ("test", 443),
    })
    db = FakeDatabase()
    response = asyncio.run(auth.logout(request, Response(), db))
    assert session.revoked_at is not None
    assert db.committed is True
    assert response.status_code == 204
