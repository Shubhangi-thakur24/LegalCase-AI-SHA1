import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from backend.core.config import get_settings
from backend.core.security import hash_password
from backend.database.models import User
from backend.database.session import get_db
from backend.main import app


_settings = get_settings()
TEST_DATABASE_URL = (
    os.getenv("TEST_DATABASE_URL")
    or _settings.test_database_url
    or _settings.database_url
)

if not TEST_DATABASE_URL:
    raise RuntimeError("No database URL configured for tests.")

from urllib.parse import urlparse

connect_args = {}
_parsed_host = urlparse(TEST_DATABASE_URL.replace("+asyncpg", "")).hostname
if _parsed_host not in {"localhost", "127.0.0.1", "::1"}:
    connect_args["ssl"] = "require"

engine = create_async_engine(
    TEST_DATABASE_URL,
    connect_args=connect_args,
    poolclass=NullPool,
)

TestingSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def override_get_db():
    async with TestingSessionLocal() as session:
        yield session


@pytest.fixture
def client():
    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


@pytest.fixture
async def db_session():
    async with TestingSessionLocal() as session:
        yield session


@pytest.fixture
async def user_a(db_session):
    user = User(
        email=f"user_a_{uuid.uuid4().hex}@example.com",
        password_hash=hash_password("Password123!"),
        full_name="User A",
        role="USER",
        is_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def user_b(db_session):
    user = User(
        email=f"user_b_{uuid.uuid4().hex}@example.com",
        password_hash=hash_password("Password456!"),
        full_name="User B",
        role="USER",
        is_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
def auth_headers():
    from backend.core.jwt_service import create_access_token

    def build_headers(user):
        token = create_access_token(user.id, user.role)
        return {"Authorization": f"Bearer {token}"}

    return build_headers
