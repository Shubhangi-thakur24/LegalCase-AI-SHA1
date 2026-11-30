"""Tests for the eCourtsIndia provider client.

Every test runs against a mocked transport. No test needs the live
provider, and no test asserts a live result.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from backend.ecourts.client import (
    ECourtsClient,
    dedup_key,
    render_case_record,
    validate_record,
)
from backend.ecourts.config import ECourtsProviderConfig
from backend.ecourts.errors import (
    ECourtsAuthenticationError,
    ECourtsNotConfigured,
    ECourtsProviderDisabled,
    ECourtsRateLimitedError,
    ECourtsRequestError,
    ECourtsResponseError,
    ECourtsUnavailableError,
)
from backend.ecourts.schemas import CaseRecord

SAMPLE_RECORD: dict[str, Any] = {
    "id": "record-1",
    "cnr": "ABC1234567",
    "caseType": "Civil Suit",
    "caseStatus": "Pending",
    "filingNumber": "1234/2023",
    "filingDate": "2023-05-01",
    "registrationNumber": "1234/2023",
    "registrationDate": "2023-05-01",
    "nextHearingDate": "2024-01-10",
    "decisionDate": None,
    "judges": ["Justice A"],
    "petitioners": ["Ram Lal"],
    "petitionerAdvocates": ["Advocate X"],
    "respondents": ["Shyam Das"],
    "respondentAdvocates": [],
    "actsAndSections": ["IPC 420"],
    "courtCode": "DL-01",
    "courtName": "District Court, Delhi",
    "judicialSection": "Civil",
    "caseCategory": "Money Suit",
    "benchType": "Principal",
    "aiKeywords": ["cheating", "recovery"],
    "firstHearingDate": "2023-06-02",
    "lastHearingDate": "2023-12-01",
    "stateCode": "07",
    "districtCode": "01",
    "hasOrders": True,
    "hasJudgments": False,
    "orderCount": 2,
    "interimOrderCount": 0,
    "judgmentCount": 0,
    "hearingCount": 5,
    "filingYear": 2023,
    "decisionYear": None,
}

SAMPLE_PAYLOAD: dict[str, Any] = {
    "data": {
        "results": [SAMPLE_RECORD],
        "totalHits": 1,
        "totalPages": 1,
    }
}


def make_config(**overrides: str) -> ECourtsProviderConfig:
    """Return a hermetic provider configuration."""

    env = {
        "ECOURTSINDIA_API_KEY": "test-key",
        "ECOURTSINDIA_ENABLED": "true",
        "ECOURTSINDIA_BASE_URL": "https://provider.test",
        "ECOURTSINDIA_TIMEOUT_SECONDS": "5",
        "ECOURTSINDIA_MAX_RETRIES": "0",
    }

    env.update(overrides)

    return ECourtsProviderConfig(env)


def make_client(handler, **overrides: str) -> ECourtsClient:
    """Return a client that talks to a mocked transport."""

    return ECourtsClient(
        make_config(**overrides),
        transport=httpx.MockTransport(handler),
    )


def json_handler(
    payload: Any,
    *,
    status_code: int = 200,
    calls: list[httpx.Request] | None = None,
):
    """Return a transport handler that answers with a JSON payload."""

    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)

        return httpx.Response(
            status_code,
            json=payload,
            headers={"content-type": "application/json"},
        )

    return handler


# ----------------------------------------------------------------- config


def test_the_api_key_is_read_from_the_canonical_name() -> None:
    config = ECourtsProviderConfig({"ECOURTSINDIA_API_KEY": "abc"})

    assert config.api_key == "abc"
    assert config.is_configured is True


def test_the_api_key_is_read_from_a_legacy_alias() -> None:
    config = ECourtsProviderConfig({"ECOURT_WEBAPI_KEY": "legacy"})

    assert config.api_key == "legacy"


def test_the_canonical_name_wins_over_a_legacy_alias() -> None:
    config = ECourtsProviderConfig(
        {
            "ECOURTSINDIA_API_KEY": "canonical",
            "ECOURT_WEBAPI_KEY": "legacy",
        }
    )

    assert config.api_key == "canonical"


def test_the_provider_is_disabled_by_default() -> None:
    config = ECourtsProviderConfig({})

    assert config.enabled is False
    assert config.is_available is False


def test_a_disabled_provider_reports_itself_as_disabled() -> None:
    config = make_config(ECOURTSINDIA_ENABLED="false")

    with pytest.raises(ECourtsProviderDisabled):
        config.require_available()


def test_a_provider_without_a_key_reports_itself_as_unconfigured() -> None:
    config = make_config(ECOURTSINDIA_API_KEY="")

    with pytest.raises(ECourtsNotConfigured):
        config.require_available()


def test_the_host_does_not_carry_the_key() -> None:
    config = make_config(ECOURTSINDIA_API_KEY="secret-key")

    assert config.host == "provider.test"
    assert "secret-key" not in config.host


@pytest.mark.parametrize(
    "page_size",
    [0, -1, 11, True, "five"],
)
def test_an_out_of_range_page_size_is_rejected(page_size: Any) -> None:
    config = make_config()

    with pytest.raises(ValueError):
        config.validate_search_params(query="test", page_size=page_size)


def test_an_empty_query_is_rejected() -> None:
    config = make_config()

    with pytest.raises(ValueError):
        config.validate_search_params(query="   ", page_size=5)


# --------------------------------------------------------------- searching


async def test_a_search_returns_the_normalized_records() -> None:
    calls: list[httpx.Request] = []
    client = make_client(json_handler(SAMPLE_PAYLOAD, calls=calls))

    response = await client.search_cases("constitutional law", page_size=5)

    assert response.provider == "ecourtsindia"
    assert response.query == "constitutional law"
    assert response.total_results == 1
    assert len(response.cases) == 1

    record = response.cases[0]

    assert record.cnr == "ABC1234567"
    assert record.case_type == "Civil Suit"
    assert record.court_name == "District Court, Delhi"
    assert record.petitioners == ["Ram Lal"]
    assert record.acts_and_sections == ["IPC 420"]
    assert record.source_provider == "ecourtsindia"
    assert record.raw_source == SAMPLE_RECORD
    assert record.search_query == "constitutional law"
    assert record.search_page_size == 5


async def test_a_search_sends_the_bearer_token() -> None:
    calls: list[httpx.Request] = []
    client = make_client(json_handler(SAMPLE_PAYLOAD, calls=calls))

    await client.search_cases("constitutional law")

    assert calls[0].headers["authorization"] == "Bearer test-key"
    assert calls[0].headers["x-correlation-id"]
    assert calls[0].url.path == "/api/partner/search"


async def test_a_search_reports_the_pagination_parameters() -> None:
    calls: list[httpx.Request] = []
    client = make_client(json_handler(SAMPLE_PAYLOAD, calls=calls))

    await client.search_cases("constitutional law", page_size=5, page_number=2)

    assert calls[0].url.params["query"] == "constitutional law"
    assert calls[0].url.params["pageSize"] == "5"
    assert calls[0].url.params["page"] == "2"


async def test_a_search_of_a_disabled_provider_fails() -> None:
    client = make_client(
        json_handler(SAMPLE_PAYLOAD),
        ECOURTSINDIA_ENABLED="false",
    )

    with pytest.raises(ECourtsProviderDisabled):
        await client.search_cases("constitutional law")


async def test_a_rejected_credential_is_reported_as_an_authentication_error() -> None:
    client = make_client(json_handler({"message": "unauthorized"}, status_code=401))

    with pytest.raises(ECourtsAuthenticationError):
        await client.search_cases("constitutional law")


async def test_a_rejected_request_is_reported_as_a_request_error() -> None:
    client = make_client(json_handler({"message": "bad query"}, status_code=400))

    with pytest.raises(ECourtsRequestError):
        await client.search_cases("constitutional law")


async def test_a_rate_limited_provider_is_reported() -> None:
    calls: list[httpx.Request] = []
    client = make_client(
        json_handler({"message": "slow down"}, status_code=429, calls=calls),
        ECOURTSINDIA_MAX_RETRIES="1",
    )

    with pytest.raises(ECourtsRateLimitedError):
        await client.search_cases("constitutional law")

    assert len(calls) == 2


async def test_a_transient_failure_is_retried() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)

        if len(calls) == 1:
            return httpx.Response(503, json={"message": "unavailable"})

        return httpx.Response(
            200,
            json=SAMPLE_PAYLOAD,
            headers={"content-type": "application/json"},
        )

    client = make_client(handler, ECOURTSINDIA_MAX_RETRIES="1")

    response = await client.search_cases("constitutional law")

    assert len(calls) == 2
    assert len(response.cases) == 1


async def test_a_failing_provider_is_reported_as_unavailable() -> None:
    client = make_client(json_handler({"message": "down"}, status_code=503))

    with pytest.raises(ECourtsUnavailableError):
        await client.search_cases("constitutional law")


async def test_a_response_that_is_not_json_is_reported() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"<html>not json</html>",
            headers={"content-type": "text/html"},
        )

    client = make_client(handler)

    with pytest.raises(ECourtsResponseError):
        await client.search_cases("constitutional law")


async def test_a_response_with_an_unexpected_shape_is_reported() -> None:
    client = make_client(json_handler([1, 2, 3]))

    with pytest.raises(ECourtsResponseError):
        await client.search_cases("constitutional law")


async def test_an_empty_result_set_is_reported_as_no_records() -> None:
    client = make_client(json_handler({"results": [], "total": 0}))

    response = await client.search_cases("nothing")

    assert response.cases == []
    assert response.total_results == 0


# ----------------------------------------------------------- normalization


def test_a_record_without_identifiers_is_flagged() -> None:
    record = CaseRecord(case_type="Civil Suit")

    assert "missing_case_identifier" in validate_record(record)


def test_a_filing_date_after_the_decision_date_is_flagged() -> None:
    record = CaseRecord(
        cnr="ABC1",
        filing_date="2024-05-01",
        decision_date="2023-05-01",
    )

    assert "filing_date_after_decision_date" in validate_record(record)


def test_an_unparseable_date_is_flagged() -> None:
    record = CaseRecord(cnr="ABC1", filing_date="not-a-date")

    assert "unparseable_filing_date" in validate_record(record)


def test_a_year_that_does_not_match_the_date_is_flagged() -> None:
    record = CaseRecord(
        cnr="ABC1",
        filing_date="2023-05-01",
        filing_year=2021,
    )

    assert "filing_year_mismatch" in validate_record(record)


def test_a_consistent_record_has_no_warnings() -> None:
    record = CaseRecord(
        cnr="ABC1",
        filing_date="2023-05-01",
        filing_year=2023,
        next_hearing_date="2024-01-10",
    )

    assert validate_record(record) == []


async def test_a_duplicate_court_reference_is_removed() -> None:
    payload = {
        "data": {
            "results": [SAMPLE_RECORD, {**SAMPLE_RECORD, "id": "record-2"}],
            "totalHits": 2,
        }
    }

    client = make_client(json_handler(payload))

    response = await client.search_cases("constitutional law")

    assert len(response.cases) == 1
    assert any("duplicate" in warning for warning in response.warnings)


async def test_records_with_different_identities_are_kept() -> None:
    payload = {
        "data": {
            "results": [
                SAMPLE_RECORD,
                {**SAMPLE_RECORD, "id": "record-2", "cnr": "XYZ7654321"},
            ],
            "totalHits": 2,
        }
    }

    client = make_client(json_handler(payload))

    response = await client.search_cases("constitutional law")

    assert len(response.cases) == 2


def test_records_are_never_merged_on_the_strength_of_their_parties() -> None:
    first = CaseRecord(
        petitioners=["Ram Lal"], filing_number="1/2023", court_code="DL-01"
    )
    second = CaseRecord(
        petitioners=["Ram Lal"], filing_number="2/2023", court_code="DL-01"
    )

    assert dedup_key(first) != dedup_key(second)


def test_a_record_without_a_reliable_identity_has_no_dedup_key() -> None:
    record = CaseRecord(petitioners=["Ram Lal"])

    assert dedup_key(record) is None


async def test_a_negative_counter_is_reported_and_not_kept() -> None:
    payload = {"data": {"results": [{**SAMPLE_RECORD, "orderCount": -3}]}}

    client = make_client(json_handler(payload))

    response = await client.search_cases("constitutional law")

    record = response.cases[0]

    assert record.order_count == 0
    assert "negative_order_count" in record.validation_warnings
    assert record.raw_source["orderCount"] == -3


async def test_a_missing_field_becomes_none_and_not_an_error() -> None:
    payload = {"data": {"results": [{"id": "record-9"}]}}

    client = make_client(json_handler(payload))

    response = await client.search_cases("constitutional law")

    record = response.cases[0]

    assert record.cnr is None
    assert record.court_name is None
    assert record.petitioners == []
    assert record.has_judgments is False


# ------------------------------------------------------------- rendering


def make_record(payload: dict[str, Any]) -> CaseRecord:
    """Return a record built the way the client builds it."""

    return ECourtsClient(make_config()).normalize_case(payload)


def test_the_rendered_record_states_that_no_text_was_retrieved() -> None:
    record = make_record(SAMPLE_RECORD)

    rendered = render_case_record(record)

    assert "no judgment or order text was retrieved" in rendered
    assert "CNR: ABC1234567" in rendered
    assert "Court: District Court, Delhi" in rendered


def test_the_rendered_record_labels_the_provider_keywords() -> None:
    record = make_record(SAMPLE_RECORD)

    rendered = render_case_record(record)

    assert "not judicial reasoning" in rendered
    assert "cheating" in rendered


def test_the_rendered_record_reports_the_registry_counters() -> None:
    record = make_record(SAMPLE_RECORD)

    rendered = render_case_record(record)

    assert "2 orders" in rendered
    assert "0 judgments" in rendered