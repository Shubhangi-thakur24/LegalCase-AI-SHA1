from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from backend.core.security import hash_password, verify_password
from backend.core.super_admin_seeder import seed_super_admin


@pytest.mark.asyncio
async def test_existing_super_admin_is_reactivated_and_synced_to_configured_password():
    configured_password = f"Cfg-{uuid4().hex}!"
    previous_password = f"Prev-{uuid4().hex}!"
    admin = SimpleNamespace(
        id=uuid4(),
        role="SUPER_ADMIN",
        is_active=False,
        is_verified=False,
        password_hash=hash_password(previous_password),
    )
    db = SimpleNamespace(
        scalar=AsyncMock(return_value=admin),
        commit=AsyncMock(),
    )
    settings = SimpleNamespace(
        super_admin_email="admin@example.test",
        super_admin_password=configured_password,
    )

    with (
        patch("backend.core.super_admin_seeder.get_settings", return_value=settings),
        patch("backend.core.super_admin_seeder.password_is_in_use", new=AsyncMock(return_value=False)),
    ):
        await seed_super_admin(db)

    assert admin.is_active is True
    assert admin.is_verified is True
    assert verify_password(configured_password, admin.password_hash)
    db.commit.assert_awaited_once()
