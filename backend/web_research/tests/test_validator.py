"""Tests for citation validation."""

from __future__ import annotations

import pytest

from backend.web_research.validator import CitationValidator


class FakeRegistry:
    def __init__(self, fetch_result):
        self._fetch_result = fetch_result

    def get(self, name):
        return None

    async def fetch(self, connector_name, url):
        return self._fetch_result


def sync_run(coro):
    while True:
        try:
            val = coro.send(None)
        except StopIteration as e:
            return e.value


def test_validator_access_failed():
    from backend.web_research.connectors.base import FetchResult

    failed = FetchResult(
        url="https://example.com",
        access_failed=True,
        failure_reason="DNS resolution failed",
    )

    validator = CitationValidator(FakeRegistry(failed))
    result = sync_run(validator.validate_citation(
        citation={"url": "https://example.com"},
        claim="some claim",
    ))

    assert result["verification_status"] == "unverified"
    assert result["support_status"] == "not_evaluated"
    assert result["access_failed"] is True


def test_validator_official_source():
    from backend.web_research.connectors.base import FetchResult

    ok = FetchResult(
        url="https://indiacode.nic.in/act/14",
        title="Article 14",
        content="Article 14 guarantees equality before the law.",
        content_type="text/html",
        status_code=200,
    )

    validator = CitationValidator(FakeRegistry(ok))
    result = sync_run(validator.validate_citation(
        citation={"url": "https://indiacode.nic.in/act/14"},
        claim="Article 14 guarantees equality",
    ))

    assert result["official_source"] is True
    assert result["status_code"] == 200
    assert result["access_failed"] is False


def test_validator_uses_prefetched_content_without_fetching_again():
    from backend.web_research.connectors.base import FetchResult

    class NoFetchRegistry(FakeRegistry):
        async def fetch(self, connector_name, url):
            raise AssertionError("prefetched evidence should be reused")

    fetched = FetchResult(
        url="https://indiacode.nic.in/act/14",
        content="Article 14 guarantees equality before the law.",
        status_code=200,
    )
    result = sync_run(CitationValidator(NoFetchRegistry(None)).validate_citation(
        citation={"url": fetched.url},
        claim="Article 14 guarantees equality",
        fetched_result=fetched,
    ))
    assert result["verification_status"] == "verified"
