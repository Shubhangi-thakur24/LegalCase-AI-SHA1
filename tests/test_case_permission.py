from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from backend.core.case_permission import get_authorized_case


class FakeDatabase:
    def __init__(self, case, access=None):
        self.case = case
        self.access = access
        self.calls = 0

    async def scalar(self, _query):
        self.calls += 1
        return self.case if self.calls == 1 else self.access


@pytest.mark.asyncio
async def test_case_owner_is_authorized_without_a_case_access_row():
    user_id = uuid4()
    case = SimpleNamespace(id=uuid4(), owner_id=user_id)
    db = FakeDatabase(case)

    result = await get_authorized_case(case.id, SimpleNamespace(id=user_id), db)

    assert result is case
    assert db.calls == 1


@pytest.mark.asyncio
async def test_active_case_access_is_authorized_for_its_actual_allowed_role():
    case = SimpleNamespace(id=uuid4(), owner_id=uuid4(), security_level="RESTRICTED")
    user = SimpleNamespace(id=uuid4())
    db = FakeDatabase(case, SimpleNamespace(access_role="VIEWER"))

    result = await get_authorized_case(
        case.id,
        user,
        db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    assert result is case
    assert db.calls == 2


@pytest.mark.asyncio
async def test_case_access_with_a_disallowed_role_is_forbidden():
    case = SimpleNamespace(id=uuid4(), owner_id=uuid4(), security_level="RESTRICTED")
    user = SimpleNamespace(id=uuid4())
    db = FakeDatabase(case, SimpleNamespace(access_role="VIEWER"))

    with pytest.raises(HTTPException) as error:
        await get_authorized_case(
            case.id,
            user,
            db,
            allowed_roles={"EDITOR"},
        )

    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_user_without_active_case_access_cannot_read_the_case():
    case = SimpleNamespace(id=uuid4(), owner_id=uuid4(), security_level="RESTRICTED")
    user = SimpleNamespace(id=uuid4())
    db = FakeDatabase(case)

    with pytest.raises(HTTPException) as error:
        await get_authorized_case(case.id, user, db)

    assert error.value.status_code == 404
    assert db.calls == 2


@pytest.mark.asyncio
async def test_case_access_role_comparison_is_case_insensitive():
    case = SimpleNamespace(id=uuid4(), owner_id=uuid4(), security_level="RESTRICTED")
    user = SimpleNamespace(id=uuid4())
    db = FakeDatabase(case, SimpleNamespace(access_role="editor"))

    result = await get_authorized_case(
        case.id,
        user,
        db,
        allowed_roles={"EDITOR"},
    )

    assert result is case


@pytest.mark.asyncio
async def test_private_case_denies_existing_collaborator_even_with_cached_access():
    from unittest.mock import AsyncMock, patch

    case = SimpleNamespace(id=uuid4(), owner_id=uuid4(), security_level="PRIVATE")
    user = SimpleNamespace(id=uuid4())
    db = FakeDatabase(case)

    with patch(
        "backend.core.case_permission.get_cached_case_access",
        AsyncMock(return_value="EDITOR"),
    ):
        with pytest.raises(HTTPException) as error:
            await get_authorized_case(case.id, user, db, allowed_roles={"EDITOR"})

    assert error.value.status_code == 404
    assert db.calls == 1


@pytest.mark.asyncio
async def test_public_case_is_readable_without_case_access():
    case = SimpleNamespace(id=uuid4(), owner_id=uuid4(), security_level="PUBLIC")
    user = SimpleNamespace(id=uuid4())
    db = FakeDatabase(case, None)

    result = await get_authorized_case(
        case.id,
        user,
        db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    assert result is case
    assert db.calls == 2


@pytest.mark.asyncio
async def test_public_case_blocks_editor_without_case_access():
    case = SimpleNamespace(id=uuid4(), owner_id=uuid4(), security_level="PUBLIC")
    user = SimpleNamespace(id=uuid4())
    db = FakeDatabase(case, None)

    with pytest.raises(HTTPException) as error:
        await get_authorized_case(
            case.id,
            user,
            db,
            allowed_roles={"EDITOR"},
        )

    assert error.value.status_code == 404
