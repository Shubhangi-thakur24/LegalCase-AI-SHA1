from types import SimpleNamespace

import pytest

from backend.services import case_chat_factory


class FakeStore:
    def __init__(self, error=None):
        self.error = error
        self.initialized = False

    async def initialize(self):
        if self.error:
            raise self.error
        self.initialized = True


@pytest.mark.asyncio
async def test_case_chat_activation_initializes_vector_collection(monkeypatch):
    service = object()
    store = FakeStore()
    state = SimpleNamespace(case_chat_service=None, qdrant_store=store)
    monkeypatch.setattr(case_chat_factory, "_create_case_chat_service", lambda _: service)

    result = await case_chat_factory._get_or_create_case_chat_service(state)

    assert result is service
    assert store.initialized
    assert state.case_chat_service is service
    assert state.rag_index_ready is True
    assert state.rag_index_error is None


@pytest.mark.asyncio
async def test_case_chat_activation_does_not_cache_service_when_collection_init_fails(monkeypatch):
    store = FakeStore(RuntimeError("collection unavailable"))
    state = SimpleNamespace(case_chat_service=None, qdrant_store=store)
    monkeypatch.setattr(case_chat_factory, "_create_case_chat_service", lambda _: object())

    with pytest.raises(RuntimeError, match="collection unavailable"):
        await case_chat_factory._get_or_create_case_chat_service(state)

    assert state.case_chat_service is None
    assert state.rag_index_ready is False
    assert state.rag_index_error == "RuntimeError"


@pytest.mark.asyncio
async def test_case_chat_activation_waits_for_qdrant(monkeypatch):
    state = SimpleNamespace(case_chat_service=None, qdrant_available=False, qdrant_store=None)
    monkeypatch.setattr(case_chat_factory, "_create_case_chat_service", lambda _: pytest.fail("must not build fallback RAG"))

    with pytest.raises(RuntimeError, match="Qdrant is unavailable"):
        await case_chat_factory._get_or_create_case_chat_service(state)

    assert state.case_chat_service is None
