from uuid import uuid4
from unittest.mock import AsyncMock

import pytest
from fastapi import BackgroundTasks

from backend.api import auth
from backend.schemas.auth import RegisterRequest


class FakeDatabase:
    def __init__(self):
        self.scalar_calls = 0

    async def scalar(self, _query):
        self.scalar_calls += 1
        return None

    def add(self, user):
        user.id = uuid4()

    async def commit(self):
        pass

    async def refresh(self, _user):
        pass


@pytest.mark.asyncio
async def test_registration_returns_before_sending_verification_email(monkeypatch):
    send_email = AsyncMock()
    monkeypatch.setattr(auth, "hash_password", lambda _password: "hashed")
    monkeypatch.setattr(
        auth, "issue_verification_credentials", AsyncMock(return_value=("123456", "token", None))
    )
    monkeypatch.setattr(auth, "send_verification_email", send_email)
    payload = RegisterRequest(
        email="new-user@example.com",
        password="StrongPassword123!",
        full_name="New User",
    )
    background_tasks = BackgroundTasks()
    db = FakeDatabase()

    result = await auth.register.__wrapped__(
        object(), payload, background_tasks, db
    )

    assert result.email == "new-user@example.com"
    assert db.scalar_calls == 1
    assert send_email.await_count == 0
    await background_tasks()
    send_email.assert_awaited_once_with("new-user@example.com", "123456", "token")
