import uuid

import pytest

from backend.api.knowledge_chat import _retrieve


class Result:
    def all(self):
        return []


class FakeDB:
    statement = None

    async def scalars(self, statement):
        self.statement = statement
        return Result()


@pytest.mark.asyncio
async def test_personal_upload_search_is_scoped_to_authenticated_user():
    db = FakeDB()
    user_id = uuid.uuid4()
    assert await _retrieve(db, user_id, "contract obligations", "my_documents") == []
    compiled = db.statement.compile()
    sql = str(compiled)
    assert str(user_id) in {str(value) for value in compiled.params.values()}
    assert "library_uploads.user_id" in sql
    assert "documents" not in sql


@pytest.mark.asyncio
async def test_global_library_search_only_selects_catalog_documents():
    db = FakeDB()
    await _retrieve(db, uuid.uuid4(), "article 21 rights", "public_library")
    sql = str(db.statement.compile(compile_kwargs={"literal_binds": True}))
    assert "library_catalog_documents" in sql
    assert "library_uploads" not in sql
