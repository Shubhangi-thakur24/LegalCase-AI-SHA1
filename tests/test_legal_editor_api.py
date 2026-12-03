from __future__ import annotations

import uuid
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.api import legal_editor
from backend.core.dependencies import get_current_user
from backend.database.session import get_db
from backend.main import app


class FakeDb:
    def __init__(self, events: list[str], documents: list[Any] | None = None):
        self.events = events
        self.documents = documents or []

    async def scalars(self, statement: Any):
        self.events.append("documents")
        return SimpleNamespace(all=lambda: self.documents)


@dataclass
class FakeCitation:
    original_text: str
    status: str
    citation_type: str = "judicial"
    canonical_citation: str | None = None
    court: str | None = None
    year: int | None = None
    has_order_text: bool = False
    order_url: str | None = None
    verification_details: dict[str, Any] | None = None
    warnings: list[str] | None = None
    suggested_replacement: str | None = None


class FakeAgent:
    async def stream_draft(self, **kwargs):
        yield "agent_step", {"step": "planning"}
        yield "token", {"delta": "Draft text"}
        yield "done", {"status": "complete"}

    async def transform_selection(self, **kwargs):
        yield "agent_step", {"step": "transform"}
        yield "token", {"delta": "Rewritten"}
        yield "done", {"status": "complete"}

    async def verify_full_document_citations(self, **kwargs):
        return [FakeCitation("Case citation", "verified_with_order")]


@pytest.fixture
def editor_client(monkeypatch: pytest.MonkeyPatch):
    previous_overrides = app.dependency_overrides.copy()
    events: list[str] = []
    db = FakeDb(events, [SimpleNamespace(filename="evidence.txt", normalized_text="Evidence")])

    async def override_db():
        yield db

    async def override_user():
        return SimpleNamespace(id=uuid.uuid4(), role="USER", is_active=True)

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user
    client = TestClient(app)
    try:
        yield client, events
    finally:
        client.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


def test_editor_rejects_unauthorized_case_before_loading_documents(
    editor_client, monkeypatch: pytest.MonkeyPatch
):
    client, events = editor_client

    async def deny(*args, **kwargs):
        events.append("authorize")
        raise HTTPException(status_code=403, detail="forbidden")

    monkeypatch.setattr(legal_editor, "get_authorized_case", deny)
    response = client.post(
        f"/api/v1/cases/{uuid.uuid4()}/editor/transform",
        json={
            "selected_text": "text",
            "transform_type": "convert_to_grounds",
        },
    )

    assert response.status_code == 403
    assert events == ["authorize"]


def test_editor_endpoints_preserve_service_and_response_shapes(
    editor_client, monkeypatch: pytest.MonkeyPatch
):
    client, events = editor_client
    case_id = uuid.uuid4()
    fake_case = SimpleNamespace(id=case_id, title="Test Case")
    agent = FakeAgent()

    async def allow(*args, **kwargs):
        events.append("authorize")
        return fake_case

    async def get_agent(request):
        events.append("agent")
        return agent

    monkeypatch.setattr(legal_editor, "get_authorized_case", allow)
    monkeypatch.setattr(legal_editor, "get_legal_drafting_agent", get_agent)

    stream = client.post(
        f"/api/v1/cases/{case_id}/editor/draft/stream",
        json={"user_query": "Draft this", "draft_type": "bail"},
    )
    assert stream.status_code == 200
    assert stream.headers["content-type"].startswith("text/event-stream")
    assert "event: agent_step\ndata: {\"step\": \"planning\"}" in stream.text
    assert "event: token\ndata: {\"delta\": \"Draft text\"}" in stream.text
    assert "event: done\ndata: {\"status\": \"complete\"}" in stream.text
    assert events[:3] == ["authorize", "documents", "agent"]

    transformed = client.post(
        f"/api/v1/cases/{case_id}/editor/transform",
        json={"selected_text": "old text", "transform_type": "convert_to_grounds"},
    )
    assert transformed.json() == {
        "transformed_text": "Rewritten",
        "transform_type": "convert_to_grounds",
        "language": "en",
    }

    audit = client.post(
        f"/api/v1/cases/{case_id}/editor/verify-citations",
        json={"draft_text": "Case citation"},
    ).json()
    assert audit["total_citations"] == audit["verified_with_order"] == 1
    assert audit["citations"][0]["status"] == "verified_with_order"

    export = client.post(
        f"/api/v1/cases/{case_id}/editor/export",
        json={"draft_text": "Draft", "format": "txt"},
    ).json()
    assert export == {
        "content": "Draft",
        "format": "txt",
        "filename": "legal-draft.txt",
        "language": "en",
    }
