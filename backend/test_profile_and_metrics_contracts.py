import importlib.util
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.schemas.auth import PatchProfileRequest
from backend.database.models.user import User
from backend.api import auth as auth_api


class FakeSession:
    async def scalar(self, _query):
        return None

    async def commit(self):
        pass

    async def refresh(self, _user):
        pass

    async def rollback(self):
        pass


def test_profile_patch_keeps_omitted_fields_unchanged():
    patch = PatchProfileRequest(full_name="  A. Counsel  ")
    assert patch.full_name == "A. Counsel"
    assert patch.email is None
    assert patch.model_fields_set == {"full_name"}


def test_profile_patch_validates_email_and_supports_email_only():
    assert str(PatchProfileRequest(email="new@example.org").email) == "new@example.org"
    with pytest.raises(ValidationError):
        PatchProfileRequest(email="not-an-email")


@pytest.mark.asyncio
async def test_profile_patch_preserves_unmentioned_identity_fields():
    user = User(email="old@example.org", full_name="Old Name", role="USER", password_hash="hash")
    response = await auth_api.patch_profile(PatchProfileRequest(full_name="New Name"), user, FakeSession())
    assert user.full_name == "New Name"
    assert user.email == "old@example.org"
    assert response.email == "old@example.org"


@pytest.mark.asyncio
async def test_email_change_is_pending_until_verified(monkeypatch):
    user = User(email="old@example.org", full_name="Name", role="USER", password_hash="hash")
    sent = []

    async def credentials(email):
        return "123456", "signed-token", None

    async def send(email, code, token):
        sent.append((email, code, token))

    monkeypatch.setattr(auth_api, "issue_verification_credentials", credentials)
    monkeypatch.setattr(auth_api, "send_verification_email", send)
    response = await auth_api.patch_profile(PatchProfileRequest(email="new@example.org"), user, FakeSession())
    assert user.email == response.email == "old@example.org"
    assert user.pending_email == response.pending_email == "new@example.org"
    assert sent == [("new@example.org", "123456", "signed-token")]


def test_profile_migration_is_ordered_after_knowledge_chat_and_reversible():
    path = Path(__file__).parents[1] / "backend/alembic/versions/a91bd2e3f405_profile_email_and_api_metrics.py"
    spec = importlib.util.spec_from_file_location("profile_metrics_migration", path)
    migration = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(migration)
    assert migration.down_revision == "f9a1b2c3d4e5"
    assert callable(migration.upgrade) and callable(migration.downgrade)
