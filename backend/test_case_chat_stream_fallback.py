from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest
from starlette.requests import Request

from backend.api import cases
from backend.schemas.case_chat import CaseChatRequest


class EmptyDatabase:
    async def execute(self, _statement):
        return SimpleNamespace(all=lambda: [])


class GeneralChatService:
    def __init__(self):
        self.allow_external_tools = None

    async def stream_answer(self, **kwargs):
        self.allow_external_tools = kwargs["allow_external_tools"]
        yield "citations", []
        yield "token", "General legal information."
        yield "done", {"status": "complete"}


def _request() -> Request:
    app = SimpleNamespace(state=SimpleNamespace())
    scope = {
        "type": "http", "http_version": "1.1", "method": "POST", "scheme": "http",
        "path": "/chat", "raw_path": b"/chat", "query_string": b"", "headers": [],
        "server": ("test", 80), "client": ("test", 1), "app": app,
    }
    return Request(scope)


async def _stream_response(monkeypatch, mode: str, research_error: Exception):
    service = GeneralChatService()
    monkeypatch.setattr(cases, "get_authorized_case", _authorized_case)
    monkeypatch.setattr(cases, "get_case_chat_service", lambda _request: _service(service))
    import backend.api.web_research as web_research
    monkeypatch.setattr(web_research, "web_research_case", lambda **_: _fail(research_error))

    response = await cases.stream_chat_with_case.__wrapped__(
        request=_request(), case_id=uuid4(), payload=CaseChatRequest(query="legal query", mode=mode),
        user=SimpleNamespace(id=uuid4()), db=EmptyDatabase(),
    )
    body = "".join([part async for part in response.body_iterator])
    return body, service


def _case():
    return SimpleNamespace(security_level="PUBLIC", title="Matter", court_name=None)


async def _authorized_case(**_):
    return _case()


async def _service(service):
    return service


async def _fail(error):
    raise error


@pytest.mark.asyncio
async def test_all_mode_falls_back_to_general_chat_when_web_search_fails(monkeypatch):
    body, service = await _stream_response(monkeypatch, "all", RuntimeError("provider unavailable"))
    assert "General legal information." in body
    assert '"status": "complete"' in body
    assert '"status": "error"' not in body
    assert service.allow_external_tools is False


@pytest.mark.asyncio
async def test_explicit_web_mode_keeps_retryable_error_when_search_fails(monkeypatch):
    body, service = await _stream_response(monkeypatch, "web", RuntimeError("provider unavailable"))
    assert "Live legal research is unavailable" in body
    assert '"status": "error"' in body
    assert service.allow_external_tools is None
