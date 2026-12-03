"""Unit tests for system health endpoints."""

from types import SimpleNamespace
from unittest import mock
import httpx
import pytest
from fastapi import FastAPI

from backend.api.health import router as health_router
from backend.core.rate_limit import limiter
from backend.database.session import get_db


@pytest.fixture
def test_app():
    app = FastAPI()
    app.state.limiter = limiter
    app.include_router(health_router)
    return app


@pytest.mark.asyncio
async def test_base_health_endpoint(test_app):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "healthy"}


@pytest.mark.asyncio
async def test_redis_health_uninitialized(test_app):
    test_app.state.redis_client = None
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.get("/health/redis")
        assert resp.status_code == 200
        assert resp.json() == {"status": "unavailable", "redis": "not initialized"}


@pytest.mark.asyncio
async def test_redis_health_healthy(test_app):
    class _MockRedis:
        async def ping(self):
            return True

    test_app.state.redis_client = _MockRedis()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.get("/health/redis")
        assert resp.status_code == 200
        assert resp.json() == {"status": "healthy", "redis": "reachable"}


@pytest.mark.asyncio
async def test_redis_health_unhealthy_on_error(test_app):
    class _BrokenRedis:
        async def ping(self):
            raise RuntimeError("Connection refused")

    test_app.state.redis_client = _BrokenRedis()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.get("/health/redis")
        assert resp.status_code == 200
        assert resp.json() == {"status": "unhealthy", "redis": "connection failed"}


@pytest.mark.asyncio
async def test_db_health_healthy(test_app):
    class _MockDb:
        async def execute(self, _stmt):
            return 1

    async def _override_get_db():
        yield _MockDb()

    test_app.dependency_overrides[get_db] = _override_get_db
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.get("/health/db")
        assert resp.status_code == 200
        assert resp.json() == {"status": "healthy", "database": "connected"}


@pytest.mark.asyncio
async def test_db_health_unavailable(test_app):
    class _BrokenDb:
        async def execute(self, _stmt):
            raise RuntimeError("DB down")

    async def _override_get_db():
        yield _BrokenDb()

    test_app.dependency_overrides[get_db] = _override_get_db
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.get("/health/db")
        assert resp.status_code == 503
        assert resp.json()["detail"] == "Database unavailable"


@pytest.mark.asyncio
async def test_qdrant_health(test_app):
    class _MockQdrant:
        async def get_collections(self):
            return []

    test_app.state.qdrant_client = _MockQdrant()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=test_app), base_url="http://test") as client:
        resp = await client.get("/health/qdrant")
        assert resp.status_code == 200
        assert resp.json() == {"status": "healthy", "qdrant": "reachable"}


@pytest.mark.asyncio
async def test_llm_health(test_app):
    fake_llm = SimpleNamespace(health_check=mock.AsyncMock(return_value=True))
    with mock.patch("backend.api.health.LLMFactory.create", return_value=fake_llm):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=test_app), base_url="http://test") as client:
            resp = await client.get("/health/llm")
            assert resp.status_code == 200
            assert resp.json()["status"] == "healthy"
