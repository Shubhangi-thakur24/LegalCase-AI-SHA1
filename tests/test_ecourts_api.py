"""Tests for the court register API.

The provider is replaced by a scripted stand-in, so no request leaves
the machine and no register is contacted.
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

import pytest
from fastapi.testclient import TestClient

from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.session import get_db
from backend.ecourts.client import ECourtsClient
from backend.ecourts.config import ECourtsProviderConfig
from backend.ecourts.errors import (
    ECourtsProviderDisabled,
    ECourtsRateLimitedError,
    ECourtsUnavailableError,
)
from backend.ecourts.schemas import CaseSearchResponse
from backend.main import app

SAMPLE_RECORD: Dict[str, Any] = {
    "id": "record-1",
    "cnr": "ABC1234567",
    "caseType": "Civil Suit",
    "caseStatus": "Pending",
    "filingNumber": "1234/2023",
    "filingDate": "2023-05-01",
    "judges": ["Justice A"],
    "petitioners": ["Ram Lal"],
    "respondents": ["Shyam Das"],
    "courtCode": "DL-01",
    "courtName": "District Court, Delhi",
    "orderCount": 2,
    "hearingCount": 5,
    "filingYear": 2023,
}


def make_config(**overrides: str) -> ECourtsProviderConfig:
    env = {
        "ECOURTSINDIA_API_KEY": "test-key",
        "ECOURTSINDIA_ENABLED": "true",
        "ECOURTSINDIA_BASE_URL": "https://provider.test",
        "ECOURTSINDIA_MAX_PAGE_SIZE": "10",
    }

    env.update(overrides)

    return ECourtsProviderConfig(env)


def make_response() -> CaseSearchResponse:
    client = ECourtsClient(make_config())

    cases = [client.normalize_case(SAMPLE_RECORD)]

    return CaseSearchResponse(
        query="Ram Lal",
        page_size=5,
        page_number=1,
        total_results=1,
        total_pages=1,
        has_more=False,
        cases=cases,
    )


class FakeService:
    """A scripted stand-in for the court register client."""

    def __init__(
        self,
        response: Optional[CaseSearchResponse] = None,
        error: Optional[Exception] = None,
    ) -> None:
        self.response = response
        self.error = error
        self.config = make_config()
        self.calls: List[Dict[str, Any]] = []

    async def search_cases(
        self,
        query: str,
        *,
        page_size: int = 5,
        page_number: int = 1,
    ) -> CaseSearchResponse:
        self.calls.append(
            {"query": query, "page_size": page_size, "page_number": page_number}
        )

        if self.error is not None:
            raise self.error

        if self.response is None:
            return make_response()

        return self.response


class FakeDb:
    """A database session that answers with a prepared case."""

    def __init__(self, case: Any = None) -> None:
        self.case = case

    async def scalar(self, statement: Any) -> Any:
        return self.case


class FakeCase:
    def __init__(self, case_number: str, court_name: str) -> None:
        self.case_number = case_number
        self.court_name = court_name
        self.parties = "Ram Lal and Shyam Das"
        self.facts = "the client breached the agreement"


@pytest.fixture
def service() -> FakeService:
    return FakeService()


@pytest.fixture
def client(service: FakeService, monkeypatch: pytest.MonkeyPatch):
    async def override_get_db():
        yield FakeDb(
            FakeCase(
                case_number="1234/2023",
                court_name="District Court, Delhi",
            )
        )

    async def override_get_current_user():
        return type(
            "User",
            (),
            {"id": uuid.uuid4(), "role": "EDITOR", "is_active": True},
        )()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    limiter.enabled = False

    try:
        with TestClient(app) as test_client:
            # The startup event clears the shared services, so the stand-in
            # is installed after the application has started.
            app.state.ecourts_client = service

            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.state.ecourts_client = None
        limiter.enabled = True


# ------------------------------------------------------------------ the search


def test_a_search_returns_the_records(client: TestClient):
    response = client.post(
        "/api/v1/ecourts/cases/search",
        json={"query": "Ram Lal"},
    )

    assert response.status_code == 200

    body = response.json()

    assert body["query"] == "Ram Lal"
    assert body["provider"] == "ecourtsindia"
    assert body["case_count"] == 1
    assert body["full_text_retrieved"] is False
    assert "no judicial reasoning" in body["text_availability_note"]

    case = body["cases"][0]

    assert case["cnr"] == "ABC1234567"
    assert case["provider_rank"] == 1
    assert case["court_name"] == "District Court, Delhi"
    assert case["full_text_retrieved"] is False

    evidence = body["evidence"][0]

    assert evidence["source_ref"] == "ABC1234567"
    assert evidence["retrieval_method"] == "ecourtsindia_api"
    assert "no judgment or order text was retrieved" in evidence["passage_text"]


def test_a_search_never_returns_the_api_key(client: TestClient):
    response = client.post(
        "/api/v1/ecourts/cases/search",
        json={"query": "Ram Lal"},
    )

    assert "test-key" not in response.text


def test_a_search_without_a_query_is_refused(client: TestClient):
    response = client.post("/api/v1/ecourts/cases/search", json={})

    assert response.status_code == 422
    assert response.json()["detail"] == "The request could not be accepted."


def test_a_search_that_names_an_unreadable_case_is_refused(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    from fastapi import HTTPException
    from backend.api import ecourts as ecourts_api

    async def refuse(*args: Any, **kwargs: Any) -> None:
        raise HTTPException(status_code=404, detail="Case not found")

    monkeypatch.setattr(ecourts_api, "get_authorized_case", refuse)

    response = client.post(
        "/api/v1/ecourts/cases/search",
        json={"query": "Ram Lal", "case_id": str(uuid.uuid4())},
    )

    assert response.status_code == 404


def test_a_search_sends_the_docket_identifiers_of_the_authorized_case(
    client: TestClient,
    service: FakeService,
    monkeypatch: pytest.MonkeyPatch,
):
    from backend.api import ecourts as ecourts_api

    async def allow(*args: Any, **kwargs: Any) -> None:
        return None

    monkeypatch.setattr(ecourts_api, "get_authorized_case", allow)

    response = client.post(
        "/api/v1/ecourts/cases/search",
        json={"case_id": str(uuid.uuid4())},
    )

    assert response.status_code == 200

    query = service.calls[0]["query"]

    assert query == "1234/2023 District Court, Delhi"


def test_a_search_never_sends_the_facts_of_the_case_to_the_register(
    client: TestClient,
    service: FakeService,
    monkeypatch: pytest.MonkeyPatch,
):
    from backend.api import ecourts as ecourts_api

    async def allow(*args: Any, **kwargs: Any) -> None:
        return None

    monkeypatch.setattr(ecourts_api, "get_authorized_case", allow)

    client.post(
        "/api/v1/ecourts/cases/search",
        json={"case_id": str(uuid.uuid4())},
    )

    query = service.calls[0]["query"]

    assert "breached" not in query
    assert "Ram Lal" not in query


# ------------------------------------------------------------------ the failure


def test_a_disabled_provider_answers_with_service_unavailable(
    client: TestClient,
    service: FakeService,
):
    service.error = ECourtsProviderDisabled("disabled")

    response = client.post(
        "/api/v1/ecourts/cases/search",
        json={"query": "Ram Lal"},
    )

    assert response.status_code == 503


def test_a_rate_limited_provider_answers_with_too_many_requests(
    client: TestClient,
    service: FakeService,
):
    service.error = ECourtsRateLimitedError("slow down")

    response = client.post(
        "/api/v1/ecourts/cases/search",
        json={"query": "Ram Lal"},
    )

    assert response.status_code == 429


def test_an_unreachable_provider_answers_with_bad_gateway(
    client: TestClient,
    service: FakeService,
):
    service.error = ECourtsUnavailableError("unreachable")

    response = client.post(
        "/api/v1/ecourts/cases/search",
        json={"query": "Ram Lal"},
    )

    assert response.status_code == 502


# ------------------------------------------------------------------- the status


def test_the_status_reports_that_the_provider_is_available(
    client: TestClient,
):
    response = client.get("/api/v1/ecourts/status")

    assert response.status_code == 200

    body = response.json()

    assert body["provider"] == "ecourtsindia"
    assert body["enabled"] is True
    assert body["configured"] is True
    assert body["available"] is True
    assert body["host"] == "provider.test"
    assert body["max_page_size"] == 10
    assert "/api/partner/search" in body["verified_endpoints"]


def test_the_status_never_returns_the_api_key(client: TestClient):
    response = client.get("/api/v1/ecourts/status")

    assert "test-key" not in response.text


# -------------------------------------------------------------- the access rule


def test_a_search_without_authentication_is_refused(
    service: FakeService,
):
    app.dependency_overrides.pop(get_current_user, None)

    try:
        with TestClient(app) as test_client:
            app.state.ecourts_client = service

            response = test_client.post(
                "/api/v1/ecourts/cases/search",
                json={"query": "Ram Lal"},
            )
    finally:
        app.state.ecourts_client = None

    assert response.status_code == 401