from __future__ import annotations

from types import SimpleNamespace
import asyncio
import sys

from backend.web_research.connectors.base import ConnectorHealth, SearchConnector, SearchResult
from backend.web_research.connectors.google_search import GoogleSearchConnector
from backend.web_research.connectors.registry import ConnectorRegistry
from backend.web_research.connectors.tavily_search import TavilySearchConnector
from backend.web_research.orchestrator import WebResearchOrchestrator


class _ForbiddenError(Exception):
    pass


def test_tavily_resolve_api_key_strips_quotes():
    c = TavilySearchConnector(enabled=True, api_key='  "tvly-test-key"  ')
    assert c._resolve_api_key() == "tvly-test-key"


def test_tavily_forbidden_error_trips_cooldown_and_reports_unhealthy(monkeypatch):
    class _FakeClient:
        def __init__(self, api_key: str):
            self.api_key = api_key

        async def search(self, **_kwargs):
            raise _ForbiddenError("This request exceeds your plan's set usage limit.")

    monkeypatch.setitem(sys.modules, "tavily", SimpleNamespace(AsyncTavilyClient=_FakeClient))
    connector = TavilySearchConnector(enabled=True, api_key="tvly-test")

    hits, warnings = asyncio.run(connector.search("bail order", top_k=2, prioritize_official=False))
    assert hits == []
    assert any("forbidden" in w.lower() or "quota" in w.lower() for w in warnings)

    health = asyncio.run(connector.health())
    assert health.available is False
    assert health.failure_reason is not None


def test_orchestrator_falls_back_when_tavily_only_registry_returns_empty(monkeypatch):
    class _EmptyTavily(SearchConnector):
        name = "tavily"

        async def search(self, query: str, *, top_k: int = 10):
            return [], ["Tavily access forbidden or plan quota exceeded."]

        async def fetch(self, url: str):
            raise NotImplementedError

        async def metadata(self, url: str):
            return {}

        async def health(self):
            return ConnectorHealth(name="tavily", available=False)

    class _FallbackConnector(SearchConnector):
        name = "google_search"

        async def search(self, query: str, *, top_k: int = 10):
            return [
                SearchResult(
                    title="SCI Judgment",
                    url="https://main.sci.gov.in/judgment/1",
                    snippet="Supreme Court precedent.",
                    source="google_search",
                )
            ], []

        async def fetch(self, url: str):
            raise NotImplementedError

        async def metadata(self, url: str):
            return {}

        async def health(self):
            return ConnectorHealth(name="google_search", available=True)

    primary = ConnectorRegistry()
    primary.register(_EmptyTavily())

    fallback_reg = ConnectorRegistry()
    fallback_reg.register(_EmptyTavily())
    fallback_reg.register(_FallbackConnector())

    import backend.web_research.bootstrap as bootstrap
    monkeypatch.setattr(bootstrap, "build_registry", lambda: fallback_reg)

    orch = WebResearchOrchestrator(connector_registry=primary, validator=SimpleNamespace(), llm=None)
    hits, warnings = asyncio.run(orch._run_web_search("bail", top_k=5))
    assert len(hits) == 1
    assert hits[0].url == "https://main.sci.gov.in/judgment/1"
    assert warnings


def test_google_search_connector_avoids_deprecated_25_flash(monkeypatch):
    called_models: list[str] = []

    class _FakeModels:
        def generate_content(self, *, model: str, contents: str, config):
            called_models.append(model)
            return SimpleNamespace(
                candidates=[
                    SimpleNamespace(
                        grounding_metadata=SimpleNamespace(
                            grounding_chunks=[
                                SimpleNamespace(web=SimpleNamespace(uri="https://indiankanoon.org/doc/1/", title="Case 1"))
                            ],
                            grounding_supports=[],
                        )
                    )
                ]
            )

    class _FakeClient:
        def __init__(self, api_key: str):
            self.models = _FakeModels()

    fake_genai = SimpleNamespace(
        Client=_FakeClient,
        types=SimpleNamespace(
            GenerateContentConfig=lambda **kw: kw,
            Tool=lambda **kw: kw,
            GoogleSearch=lambda: {},
        ),
    )
    import google
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)
    monkeypatch.setattr(google, "genai", fake_genai, raising=False)
    import backend.web_research.connectors.google_search as gs
    monkeypatch.setattr(gs, "get_settings", lambda: SimpleNamespace(gemini_model="gemini-flash-latest", gemini_api_key="test"))

    conn = GoogleSearchConnector(enabled=True, api_key="test")
    hits, warnings = asyncio.run(conn.search("Article 21", top_k=2))
    assert called_models == ["gemini-3.5-flash-lite"]
    assert len(hits) == 1
    assert warnings == []
