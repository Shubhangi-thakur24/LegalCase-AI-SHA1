"""Tests for the court register agent.

The agent is exercised against a scripted stand-in for the provider, so
no request ever leaves the machine and no register is contacted.
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from backend.agent_orchestration.agents.ecourts_agent import (
    ECourtsAgent,
    METADATA_ONLY_WARNING,
    TEXT_AVAILABILITY_NOTE,
)
from backend.agent_orchestration.context import AgentContext
from backend.agent_orchestration.enums import (
    AgentStatus,
    SourceType,
    VerificationStatus,
)
from backend.agent_orchestration.schemas import AgentInput
from backend.ecourts.client import ECourtsClient
from backend.ecourts.config import ECourtsProviderConfig
from backend.ecourts.errors import (
    ECourtsAuthenticationError,
    ECourtsNotConfigured,
    ECourtsProviderDisabled,
    ECourtsRateLimitedError,
    ECourtsRequestError,
    ECourtsResponseError,
    ECourtsTimeoutError,
    ECourtsUnavailableError,
)
from backend.ecourts.schemas import CaseSearchResponse

SAMPLE_RECORD: Dict[str, Any] = {
    "id": "record-1",
    "cnr": "ABC1234567",
    "caseType": "Civil Suit",
    "caseStatus": "Pending",
    "filingNumber": "1234/2023",
    "filingDate": "2023-05-01",
    "nextHearingDate": "2024-01-10",
    "judges": ["Justice A"],
    "petitioners": ["Ram Lal"],
    "respondents": ["Shyam Das"],
    "actsAndSections": ["IPC 420"],
    "courtCode": "DL-01",
    "courtName": "District Court, Delhi",
    "aiKeywords": ["recovery"],
    "hasOrders": True,
    "hasJudgments": False,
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


def make_response(
    records: Optional[List[Dict[str, Any]]] = None,
) -> CaseSearchResponse:
    client = ECourtsClient(make_config())

    cases = [
        client.normalize_case(payload)
        for payload in (records if records is not None else [SAMPLE_RECORD])
    ]

    return CaseSearchResponse(
        query="Ram Lal",
        page_size=5,
        page_number=1,
        total_results=len(cases),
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
        max_page_size: int = 10,
    ) -> None:
        self.response = response
        self.error = error
        self.config = make_config(
            ECOURTSINDIA_MAX_PAGE_SIZE=str(max_page_size)
        )
        self.calls: List[Dict[str, Any]] = []

    async def search_cases(
        self,
        query: str,
        *,
        page_size: int = 5,
        page_number: int = 1,
    ) -> CaseSearchResponse:
        self.calls.append(
            {
                "query": query,
                "page_size": page_size,
                "page_number": page_number,
            }
        )

        if self.error is not None:
            raise self.error

        if self.response is None:
            return make_response()

        return self.response


class FakeCase:
    """A case row with only the fields the agent reads."""

    def __init__(
        self,
        case_number: Optional[str] = None,
        court_name: Optional[str] = None,
    ) -> None:
        self.case_number = case_number
        self.court_name = court_name
        self.parties = "Ram Lal and Shyam Das"
        self.facts = "the client breached the agreement on 3 May"
        self.legal_issues = "recovery of money"
        self.description = "a private description of the dispute"


class FakeDb:
    """A database session that returns one prepared case."""

    def __init__(self, case: Optional[FakeCase] = None) -> None:
        self.case = case

    async def scalar(self, statement: Any) -> Optional[FakeCase]:
        return self.case


def make_input(**overrides: Any) -> AgentInput:
    values: Dict[str, Any] = {
        "request_id": "request-1",
        "workflow_id": "workflow-1",
        "query": "Ram Lal",
        "authorized_context": {},
    }

    values.update(overrides)

    return AgentInput(**values)


def make_context(service: Any, **overrides: Any) -> AgentContext:
    values: Dict[str, Any] = {
        "user_id": "user-1",
        "ecourts_service": service,
    }

    values.update(overrides)

    return AgentContext(**values)


async def run_agent(
    agent_input: AgentInput,
    context: AgentContext,
):
    return await ECourtsAgent().execute(agent_input, "trace-1", context)


# ------------------------------------------------------------------ the result


async def test_a_search_returns_the_records_as_evidence():
    service = FakeService()

    result = await run_agent(make_input(), make_context(service))

    assert result.status == AgentStatus.SUCCESS
    assert len(result.evidence) == 1

    evidence = result.evidence[0]

    assert evidence.source_type == SourceType.RETRIEVED_CASE_RECORD
    assert evidence.source_id == "ABC1234567"
    assert evidence.document_id is None
    assert evidence.retrieval_method == "ecourtsindia_api"
    assert evidence.retrieval_rank == 1
    assert evidence.verification_status == VerificationStatus.UNVERIFIED
    assert "no judgment or order text was retrieved" in evidence.passage_text


async def test_a_search_reports_the_structured_result():
    service = FakeService()

    result = await run_agent(make_input(), make_context(service))

    structured = result.structured_data

    assert structured["query"] == "Ram Lal"
    assert structured["provider"] == "ecourtsindia"
    assert structured["case_count"] == 1
    assert structured["full_text_retrieved"] is False
    assert structured["text_availability_note"] == TEXT_AVAILABILITY_NOTE
    assert structured["cases"][0]["cnr"] == "ABC1234567"
    assert structured["cases"][0]["court_name"] == "District Court, Delhi"
    assert structured["cases"][0]["provider_rank"] == 1


async def test_a_search_counts_the_records_by_text_availability():
    service = FakeService(
        response=make_response(
            [
                SAMPLE_RECORD,
                {
                    **SAMPLE_RECORD,
                    "id": "record-2",
                    "cnr": "XYZ7654321",
                    "hasOrders": False,
                    "hasJudgments": False,
                },
            ]
        )
    )

    result = await run_agent(make_input(), make_context(service))

    structured = result.structured_data

    assert structured["case_count"] == 2
    assert structured["text_available_count"] == 1
    assert structured["metadata_only_count"] == 1


async def test_a_search_never_claims_that_text_was_retrieved():
    service = FakeService()

    result = await run_agent(make_input(), make_context(service))

    assert result.structured_data["full_text_retrieved"] is False

    for case in result.structured_data["cases"]:
        assert case["full_text_retrieved"] is False

    assert METADATA_ONLY_WARNING in result.warnings


async def test_the_evidence_carries_no_relevance_score():
    service = FakeService()

    result = await run_agent(make_input(), make_context(service))

    provenance = result.evidence[0].provenance

    assert provenance["scoring_method"] == "provider_rank"
    assert provenance["full_text_retrieved"] is False
    assert "retrieval_score" not in provenance


async def test_a_search_keeps_the_evidence_inside_the_case_scope():
    service = FakeService()
    case_id = str(uuid.uuid4())

    result = await run_agent(
        make_input(case_id=case_id),
        make_context(service, case_id=case_id),
    )

    assert result.evidence[0].case_id == case_id


async def test_a_search_does_not_leak_the_api_key():
    service = FakeService()

    result = await run_agent(make_input(), make_context(service))

    payload = str(result.structured_data) + str(result.evidence)

    assert "test-key" not in payload


async def test_a_search_reports_the_data_quality_problems_of_a_record():
    service = FakeService(
        response=make_response(
            [{**SAMPLE_RECORD, "filingDate": "not-a-date"}]
        )
    )

    result = await run_agent(make_input(), make_context(service))

    assert any(
        "unparseable_filing_date" in warning for warning in result.warnings
    )


# ----------------------------------------------------------------- the request


async def test_the_page_size_is_bounded_by_the_provider_limit():
    service = FakeService(max_page_size=3)

    await run_agent(
        make_input(authorized_context={"page_size": 50}),
        make_context(service),
    )

    assert service.calls[0]["page_size"] == 3


async def test_the_request_query_is_passed_to_the_provider():
    service = FakeService()

    await run_agent(
        make_input(query="Shyam Das"),
        make_context(service),
    )

    assert service.calls[0]["query"] == "Shyam Das"


async def test_a_query_can_come_from_the_authorized_context():
    service = FakeService()

    await run_agent(
        make_input(query=None, authorized_context={"query": "case 12"}),
        make_context(service),
    )

    assert service.calls[0]["query"] == "case 12"


async def test_the_search_page_is_passed_to_the_provider():
    service = FakeService()

    await run_agent(
        make_input(authorized_context={"page_number": 3}),
        make_context(service),
    )

    assert service.calls[0]["page_number"] == 3


# --------------------------------------------------------------- the case row


async def test_the_query_is_built_from_the_docket_identifiers():
    service = FakeService()
    case_id = str(uuid.uuid4())

    await run_agent(
        make_input(query=None, case_id=case_id),
        make_context(
            service,
            case_id=case_id,
            db=FakeDb(
                FakeCase(case_number="1234/2023", court_name="District Court")
            ),
        ),
    )

    assert service.calls[0]["query"] == "1234/2023 District Court"


async def test_the_case_facts_are_never_sent_to_the_provider():
    service = FakeService()
    case_id = str(uuid.uuid4())

    await run_agent(
        make_input(query=None, case_id=case_id),
        make_context(
            service,
            case_id=case_id,
            db=FakeDb(FakeCase(case_number="1234/2023")),
        ),
    )

    query = service.calls[0]["query"]

    assert "breached" not in query
    assert "Ram Lal" not in query
    assert "recovery" not in query


async def test_a_search_without_a_case_or_a_query_is_refused():
    service = FakeService()

    result = await run_agent(
        make_input(query=None),
        make_context(service),
    )

    assert result.status == AgentStatus.FAILED
    assert result.structured_data["error_kind"] == "invalid_request"
    assert service.calls == []


# ------------------------------------------------------------------ the failure


async def test_a_disabled_provider_is_reported_as_a_failure():
    service = FakeService(error=ECourtsProviderDisabled("disabled"))

    result = await run_agent(make_input(), make_context(service))

    assert result.status == AgentStatus.FAILED
    assert result.structured_data["error_kind"] == "provider_disabled"
    assert result.evidence == []


async def test_a_missing_key_is_reported_as_a_failure():
    service = FakeService(error=ECourtsNotConfigured("no key"))

    result = await run_agent(make_input(), make_context(service))

    assert result.status == AgentStatus.FAILED
    assert result.structured_data["error_kind"] == "provider_not_configured"


async def test_a_rejected_key_is_reported_as_a_failure():
    service = FakeService(error=ECourtsAuthenticationError("bad key"))

    result = await run_agent(make_input(), make_context(service))

    assert result.structured_data["error_kind"] == (
        "provider_authentication_failed"
    )


async def test_a_rate_limited_provider_is_reported_as_a_failure():
    service = FakeService(error=ECourtsRateLimitedError("slow down"))

    result = await run_agent(make_input(), make_context(service))

    assert result.structured_data["error_kind"] == "provider_rate_limited"


async def test_a_timeout_is_reported_as_a_failure():
    service = FakeService(error=ECourtsTimeoutError("too slow"))

    result = await run_agent(make_input(), make_context(service))

    assert result.structured_data["error_kind"] == "provider_timeout"


async def test_an_unreachable_provider_is_reported_as_a_failure():
    service = FakeService(error=ECourtsUnavailableError("unreachable"))

    result = await run_agent(make_input(), make_context(service))

    assert result.structured_data["error_kind"] == "provider_unavailable"


async def test_a_rejected_request_is_reported_as_a_failure():
    service = FakeService(error=ECourtsRequestError("bad request"))

    result = await run_agent(make_input(), make_context(service))

    assert result.structured_data["error_kind"] == (
        "provider_request_rejected"
    )


async def test_an_unreadable_response_is_reported_as_a_failure():
    service = FakeService(error=ECourtsResponseError("not json"))

    result = await run_agent(make_input(), make_context(service))

    assert result.structured_data["error_kind"] == (
        "provider_invalid_response"
    )


async def test_an_unexpected_failure_is_reported_as_a_failure():
    service = FakeService(error=RuntimeError("something else"))

    result = await run_agent(make_input(), make_context(service))

    assert result.status == AgentStatus.FAILED
    assert result.structured_data["error_kind"] == "provider_error"


async def test_a_missing_service_is_reported_as_a_failure():
    result = await run_agent(make_input(), make_context(None))

    assert result.status == AgentStatus.FAILED
    assert result.structured_data["error_kind"] == "service_unavailable"


async def test_a_failure_never_claims_that_text_was_retrieved():
    service = FakeService(error=ECourtsUnavailableError("unreachable"))

    result = await run_agent(make_input(), make_context(service))

    assert result.structured_data["full_text_retrieved"] is False