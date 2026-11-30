import uuid
import pytest
from types import SimpleNamespace
from httpx import ASGITransport, AsyncClient
from backend.main import app
from backend.core.jwt_service import create_access_token
from backend.core.dependencies import get_current_user


@pytest.mark.asyncio
async def test_admin_endpoints_reject_non_super_admin():
    """Ensure ordinary members and advocates get strictly 403 Forbidden on all admin endpoints."""
    member_user = SimpleNamespace(
        id=uuid.uuid4(),
        email="member@example.com",
        role="USER",
        is_active=True,
        is_verified=True,
    )
    # Override get_current_user to return an ordinary member
    app.dependency_overrides[get_current_user] = lambda: member_user

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            headers = {"Authorization": "Bearer fake_token"}

            # 1. Overview
            r1 = await client.get("/api/v1/admin/overview", headers=headers)
            assert r1.status_code == 403
            assert "Super-administrator access is required" in r1.text

            # 2. Analytics
            r2 = await client.get("/api/v1/admin/analytics", headers=headers)
            assert r2.status_code == 403
            assert "Super-administrator access is required" in r2.text

            # 3. Customers
            r3 = await client.get("/api/v1/admin/customers", headers=headers)
            assert r3.status_code == 403
            assert "Super-administrator access is required" in r3.text

            # 4. APIs Status
            r4 = await client.get("/api/v1/admin/apis/status", headers=headers)
            assert r4.status_code == 403
            assert "Super-administrator access is required" in r4.text

            # 5. Patch Customer Status
            r5 = await client.patch(
                f"/api/v1/admin/customers/{uuid.uuid4()}/status",
                json={"is_active": False},
                headers=headers,
            )
            assert r5.status_code == 403
            assert "Super-administrator access is required" in r5.text
    finally:
        app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.asyncio
async def test_admin_endpoints_reject_unauthenticated():
    """Ensure requests without valid authorization headers receive 401 Unauthorized."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.get("/api/v1/admin/overview")
        assert r.status_code == 401
