import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request

from backend.schemas.case import CaseCreate, CaseUpdate


def _make_request() -> Request:
    return Request({"type": "http", "method": "GET", "path": "/", "headers": []})


def test_case_schemas_accept_valid_security_tiers_and_reject_invalid():
    for tier in ("PRIVATE", "RESTRICTED", "PUBLIC"):
        created = CaseCreate(title="Test Matter", security_level=tier)
        assert created.security_level == tier
        updated = CaseUpdate(security_level=tier)
        assert updated.security_level == tier

    with pytest.raises(ValidationError):
        CaseCreate(title="Bad Tier", security_level="SECRET")

    with pytest.raises(ValidationError):
        CaseUpdate(security_level="INTERNAL")


def test_access_schemas_validate_roles_and_fields():
    from backend.schemas.case import CaseAccessMember, GrantAccessRequest

    req_viewer = GrantAccessRequest(user_email_or_id="advocate@example.com", access_role="VIEWER")
    assert req_viewer.access_role == "VIEWER"
    req_editor = GrantAccessRequest(user_email_or_id=str(uuid4()), access_role="EDITOR")
    assert req_editor.access_role == "EDITOR"

    with pytest.raises(ValidationError):
        GrantAccessRequest(user_email_or_id="advocate@example.com", access_role="ADMIN")

    with pytest.raises(ValidationError):
        GrantAccessRequest(user_email_or_id="   ", access_role="VIEWER")

    member = CaseAccessMember(
        user_id=uuid4(),
        case_id=uuid4(),
        access_role="EDITOR",
        email="co.counsel@example.com",
        full_name="Co Counsel",
        granted_at=datetime.now(timezone.utc),
    )
    assert member.access_role == "EDITOR"


def test_owner_can_update_security_level_and_invalidates_cache():
    from backend.api.cases import update_case

    owner_id = uuid4()
    case_id = uuid4()
    now = datetime.now(timezone.utc)
    case_obj = SimpleNamespace(
        id=case_id,
        owner_id=owner_id,
        title="State v. Verma",
        description=None,
        language="en",
        status="ACTIVE",
        security_level="PRIVATE",
        case_type=None,
        court_name=None,
        case_number=None,
        parties=None,
        facts=None,
        legal_issues=None,
        filing_date=None,
        incident_date=None,
        citation=None,
        bench=None,
        judges=None,
        judgment_date=None,
        legal_provisions=[],
        procedural_history=None,
        outcome=None,
        created_at=now,
        updated_at=now,
    )
    owner = SimpleNamespace(id=owner_id, email="owner@example.com", full_name="Owner")
    db = MagicMock()
    db.execute = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    async def _run():
        with (
            patch("backend.api.cases.get_authorized_case", AsyncMock(return_value=case_obj)),
            patch("backend.api.cases.invalidate_case_access", AsyncMock()) as mock_invalidate,
        ):
            for next_tier in ("RESTRICTED", "PUBLIC", "PRIVATE"):
                res = await update_case(
                    request=_make_request(),
                    case_id=case_id,
                    payload=CaseUpdate(security_level=next_tier),
                    user=owner,
                    db=db,
                )
                assert res.security_level == next_tier
                assert case_obj.security_level == next_tier
            assert mock_invalidate.await_count == 3
            mock_invalidate.assert_awaited_with(case_id)
            assert db.execute.await_count == 2

    asyncio.run(_run())


def test_non_owner_cannot_change_security_level():
    from backend.api.cases import update_case

    owner_id = uuid4()
    editor_id = uuid4()
    case_id = uuid4()
    case_obj = SimpleNamespace(id=case_id, owner_id=owner_id, security_level="RESTRICTED")
    editor = SimpleNamespace(id=editor_id, email="editor@example.com", full_name="Editor")
    db = MagicMock()
    db.commit = AsyncMock()

    async def _run():
        with (
            patch("backend.api.cases.get_authorized_case", AsyncMock(return_value=case_obj)),
            patch("backend.api.cases.invalidate_case_access", AsyncMock()) as mock_invalidate,
        ):
            with pytest.raises(HTTPException) as exc:
                await update_case(
                    request=_make_request(),
                    case_id=case_id,
                    payload=CaseUpdate(security_level="PUBLIC"),
                    user=editor,
                    db=db,
                )
            assert exc.value.status_code == 403
            db.commit.assert_not_awaited()
            mock_invalidate.assert_not_awaited()

    asyncio.run(_run())


def test_list_cases_includes_public_cases():
    from backend.api.cases import list_cases

    user = SimpleNamespace(id=uuid4())
    captured_stmts = []

    class FakeResult:
        def all(self):
            return []

    async def fake_scalars(stmt):
        captured_stmts.append(stmt)
        return FakeResult()

    db = MagicMock()
    db.scalar = AsyncMock(return_value=0)
    db.scalars = AsyncMock(side_effect=fake_scalars)

    asyncio.run(list_cases(request=_make_request(), limit=50, offset=0, user=user, db=db))
    assert len(captured_stmts) == 1
    compiled = str(captured_stmts[0].compile(compile_kwargs={"literal_binds": True}))
    assert "security_level" in compiled
    assert "PUBLIC" in compiled
    assert "PRIVATE" in compiled


def test_private_case_cannot_grant_collaborator_access():
    from backend.api.cases import grant_case_access
    from backend.schemas.case import GrantAccessRequest

    owner_id = uuid4()
    case_id = uuid4()
    owner = SimpleNamespace(id=owner_id, email="owner@example.com", full_name="Owner")
    case_obj = SimpleNamespace(id=case_id, owner_id=owner_id, security_level="PRIVATE")
    db = MagicMock()
    db.scalar = AsyncMock()

    async def _run():
        with patch("backend.api.cases.get_authorized_case", AsyncMock(return_value=case_obj)):
            with pytest.raises(HTTPException) as exc:
                await grant_case_access(
                    request=_make_request(),
                    case_id=case_id,
                    payload=GrantAccessRequest(user_email_or_id="junior@example.com", access_role="VIEWER"),
                    user=owner,
                    db=db,
                )
        assert exc.value.status_code == 409
        db.scalar.assert_not_awaited()

    asyncio.run(_run())


def test_document_listing_excludes_private_shared_cases_and_includes_public_cases():
    from starlette.requests import Request
    from backend.api.documents import list_documents_across_cases

    user = SimpleNamespace(id=uuid4())
    captured_stmts = []

    class FakeResult:
        def all(self):
            return []

    async def fake_scalars(stmt):
        captured_stmts.append(stmt)
        return FakeResult()

    db = MagicMock()
    db.scalar = AsyncMock(return_value=0)
    db.scalars = AsyncMock(side_effect=fake_scalars)
    request = Request({"type": "http", "method": "GET", "path": "/api/v1/documents", "headers": [], "client": ("127.0.0.1", 12345)})

    asyncio.run(list_documents_across_cases(request=request, page_size=50, status=None, user=user, db=db))
    compiled = str(captured_stmts[0].compile(compile_kwargs={"literal_binds": True}))
    assert "PRIVATE" in compiled
    assert "PUBLIC" in compiled


def test_grant_access_creates_and_reactivates_and_invalidates_cache():
    from backend.api.cases import grant_case_access
    from backend.database.models import CaseAccess
    from backend.schemas.case import GrantAccessRequest

    owner_id = uuid4()
    target_id = uuid4()
    case_id = uuid4()
    owner = SimpleNamespace(id=owner_id, email="owner@example.com", full_name="Owner")
    target_user = SimpleNamespace(id=target_id, email="junior@chambers.in", full_name="Junior Counsel")
    case_obj = SimpleNamespace(id=case_id, owner_id=owner_id, security_level="RESTRICTED")

    # Case 1: New grant by email
    db_new = MagicMock()
    db_new.scalar = AsyncMock(side_effect=[target_user, None])
    db_new.add = MagicMock()
    db_new.commit = AsyncMock()
    db_new.refresh = AsyncMock()

    async def _run_new():
        with (
            patch("backend.api.cases.get_authorized_case", AsyncMock(return_value=case_obj)),
            patch("backend.api.cases.invalidate_case_access", AsyncMock()) as mock_invalidate,
        ):
            member = await grant_case_access(
                request=_make_request(),
                case_id=case_id,
                payload=GrantAccessRequest(user_email_or_id="junior@chambers.in", access_role="EDITOR"),
                user=owner,
                db=db_new,
            )
            assert member.user_id == target_id
            assert member.case_id == case_id
            assert member.access_role == "EDITOR"
            assert member.email == "junior@chambers.in"
            added = db_new.add.call_args[0][0]
            assert isinstance(added, CaseAccess)
            assert added.revoked_at is None
            mock_invalidate.assert_awaited_once_with(case_id)

    asyncio.run(_run_new())

    # Case 2: Reactivate previously revoked grant by UUID
    revoked_row = CaseAccess(
        case_id=case_id,
        user_id=target_id,
        access_role="VIEWER",
        granted_by=owner_id,
        granted_at=datetime.now(timezone.utc),
        revoked_at=datetime.now(timezone.utc),
    )
    db_reactivate = MagicMock()
    db_reactivate.scalar = AsyncMock(side_effect=[target_user, revoked_row])
    db_reactivate.add = MagicMock()
    db_reactivate.commit = AsyncMock()
    db_reactivate.refresh = AsyncMock()

    async def _run_reactivate():
        with (
            patch("backend.api.cases.get_authorized_case", AsyncMock(return_value=case_obj)),
            patch("backend.api.cases.invalidate_case_access", AsyncMock()) as mock_invalidate,
        ):
            member = await grant_case_access(
                request=_make_request(),
                case_id=case_id,
                payload=GrantAccessRequest(user_email_or_id=str(target_id), access_role="VIEWER"),
                user=owner,
                db=db_reactivate,
            )
            assert member.access_role == "VIEWER"
            assert revoked_row.revoked_at is None
            db_reactivate.add.assert_not_called()
            mock_invalidate.assert_awaited_once_with(case_id)

    asyncio.run(_run_reactivate())


def test_non_owner_cannot_grant_or_revoke_access():
    from backend.api.cases import grant_case_access, revoke_case_access
    from backend.schemas.case import GrantAccessRequest

    owner_id = uuid4()
    other_id = uuid4()
    case_id = uuid4()
    case_obj = SimpleNamespace(id=case_id, owner_id=owner_id, security_level="RESTRICTED")
    other_user = SimpleNamespace(id=other_id, email="other@example.com", full_name="Other")
    db = MagicMock()
    db.commit = AsyncMock()

    async def _run():
        with (
            patch("backend.api.cases.get_authorized_case", AsyncMock(return_value=case_obj)),
            patch("backend.api.cases.invalidate_case_access", AsyncMock()) as mock_invalidate,
        ):
            with pytest.raises(HTTPException) as grant_exc:
                await grant_case_access(
                    request=_make_request(),
                    case_id=case_id,
                    payload=GrantAccessRequest(user_email_or_id="someone@example.com", access_role="VIEWER"),
                    user=other_user,
                    db=db,
                )
            assert grant_exc.value.status_code == 403

            with pytest.raises(HTTPException) as revoke_exc:
                await revoke_case_access(
                    request=_make_request(),
                    case_id=case_id,
                    target_user_id=uuid4(),
                    user=other_user,
                    db=db,
                )
            assert revoke_exc.value.status_code == 403
            mock_invalidate.assert_not_awaited()

    asyncio.run(_run())


def test_list_and_revoke_access_sets_revoked_at_and_invalidates_cache():
    from backend.api.cases import list_case_access, revoke_case_access
    from backend.database.models import CaseAccess

    owner_id = uuid4()
    target_id = uuid4()
    case_id = uuid4()
    now = datetime.now(timezone.utc)
    owner = SimpleNamespace(id=owner_id, email="owner@example.com", full_name="Owner")
    case_obj = SimpleNamespace(id=case_id, owner_id=owner_id, security_level="RESTRICTED")
    access_row = CaseAccess(
        case_id=case_id,
        user_id=target_id,
        access_role="EDITOR",
        granted_by=owner_id,
        granted_at=now,
        revoked_at=None,
    )
    target_user = SimpleNamespace(id=target_id, email="junior@chambers.in", full_name="Junior Counsel")

    class FakeExecResult:
        def all(self):
            return [(access_row, target_user)]

    db_list = MagicMock()
    db_list.execute = AsyncMock(return_value=FakeExecResult())

    db_revoke = MagicMock()
    db_revoke.scalar = AsyncMock(return_value=access_row)
    db_revoke.commit = AsyncMock()

    async def _run():
        with (
            patch("backend.api.cases.get_authorized_case", AsyncMock(return_value=case_obj)),
            patch("backend.api.cases.invalidate_case_access", AsyncMock()) as mock_invalidate,
        ):
            members = await list_case_access(
                request=_make_request(),
                case_id=case_id,
                user=owner,
                db=db_list,
            )
            assert len(members) == 1
            assert members[0].user_id == target_id
            assert members[0].email == "junior@chambers.in"
            assert members[0].access_role == "EDITOR"

            resp = await revoke_case_access(
                request=_make_request(),
                case_id=case_id,
                target_user_id=target_id,
                user=owner,
                db=db_revoke,
            )
            assert resp.status_code == 204
            assert access_row.revoked_at is not None
            db_revoke.commit.assert_awaited_once()
            mock_invalidate.assert_awaited_once_with(case_id)

    asyncio.run(_run())
