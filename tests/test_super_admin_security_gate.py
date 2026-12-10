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


@pytest.mark.asyncio
async def test_super_admin_suspend_customer_updates_status_and_logs_audit_detail():
    """Verify PATCH /admin/customers/{id}/status succeeds with AuditLog(detail=...) and blocks suspended access."""
    from unittest.mock import AsyncMock, MagicMock
    from fastapi import HTTPException
    from backend.api.admin import CustomerStatusUpdate, update_customer_status
    from backend.database.session import get_db

    target_id = uuid.uuid4()
    admin_id = uuid.uuid4()
    admin_user = SimpleNamespace(
        id=admin_id,
        email="superadmin@example.com",
        role="SUPER_ADMIN",
        is_active=True,
        is_verified=True,
    )
    target_user = SimpleNamespace(
        id=target_id,
        email="suspended@example.com",
        role="USER",
        is_active=True,
        is_verified=True,
    )

    added_objects: list[object] = []
    mock_db = MagicMock()
    mock_db.scalar = AsyncMock(return_value=target_user)
    mock_db.execute = AsyncMock()
    mock_db.add = MagicMock(side_effect=added_objects.append)
    mock_db.commit = AsyncMock()
    mock_db.refresh = AsyncMock()

    app.dependency_overrides[get_current_user] = lambda: admin_user
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            res = await client.patch(
                f"/api/v1/admin/customers/{target_id}/status",
                json={"is_active": False},
                headers={"Authorization": f"Bearer {create_access_token(admin_id, 'SUPER_ADMIN')}"},
            )
        assert res.status_code == 200
        body = res.json()
        assert body["is_active"] is False
        assert target_user.is_active is False
        assert len(added_objects) == 1
        assert added_objects[0].detail["new_status"] is False
        assert added_objects[0].detail["sessions_revoked"] is True

        # Verify get_current_user rejects the suspended user's existing valid token
        mock_db.scalar = AsyncMock(return_value=target_user)
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(
                credentials=SimpleNamespace(credentials=create_access_token(target_id, "USER")),
                db=mock_db,
            )
        assert exc_info.value.status_code == 401
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)
