import asyncio
import sys
from types import SimpleNamespace

import pytest

from backend.web_research.connectors import tavily_search
from backend.web_research.connectors.tavily_search import TavilySearchConnector


@pytest.fixture
def fake_tavily(monkeypatch):
    calls = []

    class Client:
        def __init__(self, **kwargs):
            pass

        async def search(self, **kwargs):
            calls.append(kwargs)
            await asyncio.sleep(0.01)
            return {
                "request_id": "test-request",
                "results": [{"url": "https://sci.gov.in/judgment", "title": "Judgment", "content": "Text"}],
            }

    monkeypatch.setitem(sys.modules, "tavily", SimpleNamespace(AsyncTavilyClient=Client))
    monkeypatch.setattr(tavily_search, "_search_inflight", {})
    monkeypatch.setattr(tavily_search, "_extract_inflight", {})
    monkeypatch.setattr(tavily_search, "_cooldown_state", {"until": 0.0, "reason": None})
    monkeypatch.setattr(
        tavily_search,
        "get_settings",
        lambda: SimpleNamespace(web_search_provider="tavily", tavily_api_key="test-key"),
    )
    return calls


@pytest.mark.asyncio
async def test_official_search_uses_one_request_and_prefers_official_domains(fake_tavily):
    hits, warnings = await TavilySearchConnector(api_key="test-key").search("article 21")

    assert not warnings
    assert hits[0].url == "https://sci.gov.in/judgment"
    assert len(fake_tavily) == 1
    assert fake_tavily[0]["include_domains_mode"] == "prefer"
    assert "sci.gov.in" in fake_tavily[0]["include_domains"]
    assert fake_tavily[0]["include_images"]
    assert fake_tavily[0]["max_age_hours"] == 0


@pytest.mark.asyncio
async def test_duplicate_concurrent_queries_share_one_request(fake_tavily):
    connector = TavilySearchConnector(api_key="test-key")
    results = await asyncio.gather(
        connector.search("  Article   21 "),
        TavilySearchConnector(api_key="test-key").search("article 21"),
    )

    assert len(fake_tavily) == 1
    assert results[0][0][0].url == results[1][0][0].url


@pytest.mark.asyncio
async def test_repeated_query_fetches_fresh_results(fake_tavily):
    first = await TavilySearchConnector(api_key="test-key").search("article 21")
    second = await TavilySearchConnector(api_key="test-key").search("article 21")

    assert len(fake_tavily) == 2
    assert first[0][0].url == second[0][0].url


@pytest.mark.asyncio
async def test_provider_selection_prevents_tavily_call(fake_tavily, monkeypatch):
    monkeypatch.setattr(
        tavily_search,
        "get_settings",
        lambda: SimpleNamespace(web_search_provider="duckduckgo", tavily_api_key="test-key"),
    )

    hits, warnings = await TavilySearchConnector(api_key="test-key").search("article 21")

    assert not hits
    assert warnings == ["Tavily is not the configured web search provider."]
    assert not fake_tavily


@pytest.mark.asyncio
async def test_quota_failure_is_not_retried_during_cooldown(fake_tavily, monkeypatch):
    class FailingClient:
        def __init__(self, **kwargs):
            pass

        async def search(self, **kwargs):
            fake_tavily.append(kwargs)
            raise RuntimeError("403 usage limit")

    monkeypatch.setitem(sys.modules, "tavily", SimpleNamespace(AsyncTavilyClient=FailingClient))
    connector = TavilySearchConnector(api_key="test-key")

    await connector.search("article 21")
    await connector.search("article 21")

    assert len(fake_tavily) == 1


@pytest.mark.asyncio
async def test_duplicate_concurrent_extract_url_shares_request(fake_tavily, monkeypatch):
    calls = []

    class ExtractClient:
        def __init__(self, **kwargs):
            pass

        async def extract(self, **kwargs):
            calls.append(kwargs)
            return {"results": [{"url": kwargs["urls"][0], "raw_content": "Judgment text"}]}

    monkeypatch.setitem(sys.modules, "tavily", SimpleNamespace(AsyncTavilyClient=ExtractClient))
    connector = TavilySearchConnector(api_key="test-key")

    first, second = await asyncio.gather(
        connector.fetch("https://example.com/judgment"),
        TavilySearchConnector(api_key="test-key").fetch("https://example.com/judgment"),
    )

    assert len(calls) == 1
    assert first.content == second.content == "Judgment text"


def test_registry_uses_only_the_configured_general_search_provider(monkeypatch):
    from backend.web_research import bootstrap

    monkeypatch.setattr(
        bootstrap,
        "get_settings",
        lambda: SimpleNamespace(
            web_search_enabled=True,
            web_search_provider="tavily",
            web_search_timeout_seconds=10,
            web_search_max_retries=1,
            web_search_rate_limit_per_minute=30,
        ),
    )

    registry = bootstrap.build_registry()

    assert registry.get("tavily").enabled
    assert not registry.get("google_search").enabled
    assert not registry.get("duckduckgo").enabled
