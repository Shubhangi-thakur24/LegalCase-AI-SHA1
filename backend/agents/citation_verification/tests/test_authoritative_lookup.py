from types import SimpleNamespace

import pytest

from backend.agents.citation_verification.verifier import verify, verify_authoritative_source


class FakeConnector:
    async def search(self, query, *, top_k):
        return [SimpleNamespace(title="AIR 2014 SC 273", url="https://main.sci.gov.in/judgments/1", snippet="")], []

    async def fetch(self, url):
        return SimpleNamespace(access_failed=False, title="Judgment", content="AIR 2014 SC 273")


class FakeRegistry:
    def get(self, name):
        return FakeConnector() if name == "supreme_court" else None


@pytest.mark.asyncio
async def test_authoritative_lookup_requires_exact_text_on_official_host(monkeypatch):
    monkeypatch.setattr("backend.agents.citation_verification.verifier.get_settings", lambda: SimpleNamespace(
        web_search_enabled=True, web_search_timeout_seconds=1
    ))
    monkeypatch.setattr("backend.web_research.bootstrap.build_registry", FakeRegistry)

    result = await verify_authoritative_source("AIR 2014 SC 273", verify("AIR 2014 SC 273"))

    assert result.source_existence_status == "verified"
    assert result.authoritative_lookup_status == "MATCHED_OFFICIAL_SOURCE"
    assert result.verification_status == "UNVERIFIED"
    assert "overruled status remain unverified" in result.limitations[0]


@pytest.mark.asyncio
async def test_lookup_failure_never_marks_a_citation_verified(monkeypatch):
    monkeypatch.setattr("backend.agents.citation_verification.verifier.get_settings", lambda: SimpleNamespace(
        web_search_enabled=True, web_search_timeout_seconds=1
    ))

    class EmptyRegistry:
        def get(self, name):
            return None

    monkeypatch.setattr("backend.web_research.bootstrap.build_registry", EmptyRegistry)
    result = await verify_authoritative_source("AIR 2014 SC 273", verify("AIR 2014 SC 273"))

    assert result.source_existence_status == "not_assessed"
    assert result.verification_status == "UNVERIFIED"
    assert result.authoritative_lookup_status == "NO_EXACT_OFFICIAL_MATCH"
