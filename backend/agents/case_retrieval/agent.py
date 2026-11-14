"""The agent that reads live court records.

The agent searches the eCourtsIndia register and reports the records it
received. It never claims that the text of an order or a judgment was
read: a register search returns metadata about a case, and the text of a
document is a separate retrieval that this agent does not perform.

Only the docket identifiers of an authorized case are ever sent to the
provider. The facts, the parties and the legal issues of a case stay
inside the platform and are never handed to a third party.

The agent is deterministic. The same query against the same register
state produces the same result, and no language model is involved.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import select

from backend.agent_orchestration.base import BaseAgent
from backend.agent_orchestration.context import AgentContext
from backend.agent_orchestration.enums import (
    AgentStatus,
    SourceType,
    VerificationStatus,
)
from backend.agent_orchestration.schemas import (
    AgentInput,
    AgentResult,
    EvidenceItem,
)
from backend.database.models import Case
from backend.ecourts.client import render_case_record
from backend.ecourts.errors import (
    ECourtsAuthenticationError,
    ECourtsConfigurationError,
    ECourtsNotConfigured,
    ECourtsProviderDisabled,
    ECourtsRateLimitedError,
    ECourtsRequestError,
    ECourtsResponseError,
    ECourtsTimeoutError,
    ECourtsUnavailableError,
)
from backend.ecourts.schemas import CaseRecord, CaseSearchResponse

logger = logging.getLogger(__name__)

ECOURTS_AGENT_ID = "ecourts"

RETRIEVAL_METHOD = "ecourtsindia_api"

DEFAULT_PAGE_SIZE = 5

# The register reports which documents exist on a case. It does not
# return their text, so a search never yields judicial reasoning.
TEXT_AVAILABILITY_NOTE = (
    "Registry metadata only. The court register reports which orders and "
    "judgments exist on a case, but the text of those documents was not "
    "retrieved, so no judicial reasoning is available from this search."
)

METADATA_ONLY_WARNING = (
    "Only registry metadata was retrieved. No judgment or order text is "
    "available from this search."
)

# The failure kinds the API layer maps onto HTTP statuses.
ERROR_KIND_DISABLED = "provider_disabled"
ERROR_KIND_NOT_CONFIGURED = "provider_not_configured"
ERROR_KIND_AUTHENTICATION = "provider_authentication_failed"
ERROR_KIND_RATE_LIMITED = "provider_rate_limited"
ERROR_KIND_REQUEST_REJECTED = "provider_request_rejected"
ERROR_KIND_INVALID_RESPONSE = "provider_invalid_response"
ERROR_KIND_TIMEOUT = "provider_timeout"
ERROR_KIND_UNAVAILABLE = "provider_unavailable"
ERROR_KIND_INVALID_REQUEST = "invalid_request"
ERROR_KIND_PROVIDER = "provider_error"
ERROR_KIND_SERVICE = "service_unavailable"

ERROR_MESSAGES = {
    ERROR_KIND_DISABLED: (
        "Live court records are switched off in the current configuration."
    ),
    ERROR_KIND_NOT_CONFIGURED: (
        "Live court records are not configured on this server."
    ),
    ERROR_KIND_AUTHENTICATION: (
        "The court register rejected the credentials of this server."
    ),
    ERROR_KIND_RATE_LIMITED: (
        "The court register rate limit was reached. Please try again."
    ),
    ERROR_KIND_REQUEST_REJECTED: "The court register rejected the request.",
    ERROR_KIND_INVALID_RESPONSE: (
        "The court register returned a response that could not be read."
    ),
    ERROR_KIND_TIMEOUT: (
        "The court register did not answer in time. Please try again."
    ),
    ERROR_KIND_UNAVAILABLE: (
        "The court register could not be reached. Please try again."
    ),
    ERROR_KIND_INVALID_REQUEST: "The request could not be accepted.",
    ERROR_KIND_PROVIDER: "The court register lookup failed.",
    ERROR_KIND_SERVICE: "Live court records are not available on this server.",
}


class ECourtsAgent(BaseAgent):
    """Reads live court records from the court register."""

    agent_id = ECOURTS_AGENT_ID

    async def execute(
        self,
        agent_input: AgentInput,
        trace_id: str,
        context: AgentContext,
    ) -> AgentResult:
        """Search the register and report the records it returned."""

        started = time.perf_counter()

        service = getattr(context, "ecourts_service", None)

        if service is None:
            return self._failure(
                ERROR_KIND_SERVICE,
                started=started,
                trace_id=trace_id,
            )

        query = await self._resolve_query(agent_input, context)

        if not query:
            return self._failure(
                ERROR_KIND_INVALID_REQUEST,
                started=started,
                trace_id=trace_id,
            )

        page_size = self._resolve_page_size(agent_input, context)
        page_number = self._resolve_page_number(agent_input)

        try:
            response = await service.search_cases(
                query,
                page_size=page_size,
                page_number=page_number,
            )
        except ECourtsProviderDisabled:
            return self._failure(
                ERROR_KIND_DISABLED, started=started, trace_id=trace_id
            )
        except ECourtsNotConfigured:
            return self._failure(
                ERROR_KIND_NOT_CONFIGURED, started=started, trace_id=trace_id
            )
        except ECourtsAuthenticationError:
            return self._failure(
                ERROR_KIND_AUTHENTICATION, started=started, trace_id=trace_id
            )
        except ECourtsRateLimitedError:
            return self._failure(
                ERROR_KIND_RATE_LIMITED, started=started, trace_id=trace_id
            )
        except ECourtsTimeoutError:
            return self._failure(
                ERROR_KIND_TIMEOUT, started=started, trace_id=trace_id
            )
        except ECourtsRequestError:
            return self._failure(
                ERROR_KIND_REQUEST_REJECTED,
                started=started,
                trace_id=trace_id,
            )
        except ECourtsResponseError:
            return self._failure(
                ERROR_KIND_INVALID_RESPONSE,
                started=started,
                trace_id=trace_id,
            )
        except ECourtsUnavailableError:
            return self._failure(
                ERROR_KIND_UNAVAILABLE, started=started, trace_id=trace_id
            )
        except ECourtsConfigurationError:
            return self._failure(
                ERROR_KIND_NOT_CONFIGURED, started=started, trace_id=trace_id
            )
        except ValueError:
            return self._failure(
                ERROR_KIND_INVALID_REQUEST, started=started, trace_id=trace_id
            )
        except Exception:  # noqa: BLE001 - reported, never swallowed
            logger.exception(
                "The court register lookup failed.",
                extra={"trace_id": trace_id},
            )

            return self._failure(
                ERROR_KIND_PROVIDER, started=started, trace_id=trace_id
            )

        return self._success(response, context, started=started)

    # ------------------------------------------------------------ internals

    async def _resolve_query(
        self,
        agent_input: AgentInput,
        context: AgentContext,
    ) -> str:
        """Return the text to search the register for.

        A query that the caller supplied is used as it is. When no query
        was supplied, the docket identifiers of the authorized case are
        used. Nothing else about the case is sent to the provider.
        """

        for candidate in (
            agent_input.query,
            agent_input.authorized_context.get("query"),
        ):
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()

        return await self._docket_query(agent_input, context)

    async def _docket_query(
        self,
        agent_input: AgentInput,
        context: AgentContext,
    ) -> str:
        """Return the search text built from the docket identifiers.

        Only the case number and the court name are used. The facts, the
        parties and the legal issues of the case are never sent to the
        register.
        """

        case_id = context.case_id or agent_input.case_id

        if not case_id or context.db is None:
            return ""

        try:
            identifier = UUID(str(case_id))
        except (TypeError, ValueError):
            return ""

        try:
            case = await context.db.scalar(
                select(Case).where(Case.id == identifier)
            )
        except Exception:  # noqa: BLE001 - the search still proceeds
            logger.exception("The case could not be read for the lookup.")

            return ""

        if case is None:
            return ""

        parts = [
            value
            for value in (
                getattr(case, "case_number", None),
                getattr(case, "court_name", None),
            )
            if isinstance(value, str) and value.strip()
        ]

        return " ".join(part.strip() for part in parts)

    @staticmethod
    def _resolve_page_size(
        agent_input: AgentInput,
        context: AgentContext,
    ) -> int:
        """Return the page size, bounded by the provider limit."""

        service = getattr(context, "ecourts_service", None)
        config = getattr(service, "config", None)
        max_page_size = getattr(config, "max_page_size", None)

        if (
            not isinstance(max_page_size, int)
            or isinstance(max_page_size, bool)
        ):
            max_page_size = DEFAULT_PAGE_SIZE

        requested = agent_input.authorized_context.get("page_size")

        if (
            isinstance(requested, bool)
            or not isinstance(requested, int)
            or requested < 1
        ):
            requested = DEFAULT_PAGE_SIZE

        return min(requested, max_page_size)

    @staticmethod
    def _resolve_page_number(agent_input: AgentInput) -> int:
        """Return the page to read."""

        requested = agent_input.authorized_context.get("page_number")

        if (
            isinstance(requested, bool)
            or not isinstance(requested, int)
            or requested < 1
        ):
            return 1

        return requested

    def _success(
        self,
        response: CaseSearchResponse,
        context: AgentContext,
        *,
        started: float,
    ) -> AgentResult:
        """Report the records the register returned."""

        cases: list[dict[str, Any]] = []
        evidence: list[EvidenceItem] = []
        metadata_only = 0
        text_available = 0

        for rank, record in enumerate(response.cases, start=1):
            cases.append(self._case_payload(record, rank))

            evidence.append(self._evidence_item(record, rank, context))

            if record.has_metadata_only:
                metadata_only += 1
            else:
                text_available += 1

        warnings = list(response.warnings or [])

        if response.cases:
            warnings.append(METADATA_ONLY_WARNING)

        for record in response.cases:
            for warning in record.validation_warnings:
                message = f"{record.case_identifier or 'record'}: {warning}"

                if message not in warnings:
                    warnings.append(message)

        structured: dict[str, Any] = {
            "query": response.query,
            "provider": response.provider,
            "page_size": response.page_size,
            "page_number": response.page_number,
            "total_results": response.total_results,
            "total_pages": response.total_pages,
            "has_more": response.has_more,
            "case_count": len(response.cases),
            "metadata_only_count": metadata_only,
            "text_available_count": text_available,
            "full_text_retrieved": False,
            "text_availability_note": TEXT_AVAILABILITY_NOTE,
            "retrieval_timestamp": (
                response.retrieval_timestamp.isoformat()
                if response.retrieval_timestamp
                else None
            ),
            "cases": cases,
        }

        return AgentResult(
            status=AgentStatus.SUCCESS,
            structured_data=structured,
            evidence=evidence,
            completed_stages=[ECOURTS_AGENT_ID],
            warnings=warnings,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    @staticmethod
    def _case_payload(record: CaseRecord, rank: int) -> dict[str, Any]:
        """Return the record in the shape the API layer reports."""

        return {
            "provider_rank": rank,
            "cnr": record.cnr,
            "id": record.id,
            "case_type": record.case_type,
            "case_status": record.case_status,
            "filing_number": record.filing_number,
            "filing_date": record.filing_date,
            "registration_number": record.registration_number,
            "registration_date": record.registration_date,
            "next_hearing_date": record.next_hearing_date,
            "decision_date": record.decision_date,
            "first_hearing_date": record.first_hearing_date,
            "last_hearing_date": record.last_hearing_date,
            "judges": list(record.judges),
            "petitioners": list(record.petitioners),
            "petitioner_advocates": list(record.petitioner_advocates),
            "respondents": list(record.respondents),
            "respondent_advocates": list(record.respondent_advocates),
            "acts_and_sections": list(record.acts_and_sections),
            "court_code": record.court_code,
            "court_name": record.court_name,
            "judicial_section": record.judicial_section,
            "case_category": record.case_category,
            "bench_type": record.bench_type,
            "state_code": record.state_code,
            "district_code": record.district_code,
            "ai_keywords": list(record.ai_keywords),
            "has_orders": record.has_orders,
            "has_judgments": record.has_judgments,
            "order_count": record.order_count,
            "interim_order_count": record.interim_order_count,
            "judgment_count": record.judgment_count,
            "hearing_count": record.hearing_count,
            "filing_year": record.filing_year,
            "decision_year": record.decision_year,
            "source_provider": record.source_provider,
            "retrieved_at": (
                record.retrieval_timestamp.isoformat()
                if record.retrieval_timestamp
                else None
            ),
            "validation_warnings": list(record.validation_warnings),
            "full_text_retrieved": False,
        }

    @staticmethod
    def _evidence_item(
        record: CaseRecord,
        rank: int,
        context: AgentContext,
    ) -> EvidenceItem:
        """Return the record as one piece of evidence.

        The passage states only what the register reported. The
        provider's own keywords are marked as keywords, because they are
        generated by the register and are not judicial reasoning.
        """

        identifier = record.case_identifier
        source_id = identifier or f"provider-record-{rank}"

        return EvidenceItem(
            evidence_id=f"ecourts:{source_id}",
            source_id=source_id,
            passage_text=render_case_record(record),
            source_type=SourceType.RETRIEVED_CASE_RECORD,
            document_id=None,
            page_number=None,
            paragraph_reference=None,
            retrieval_method=RETRIEVAL_METHOD,
            retrieval_rank=rank,
            verification_status=VerificationStatus.UNVERIFIED,
            case_id=context.case_id,
            provenance={
                "provider": record.source_provider,
                "cnr": record.cnr,
                "provider_record_id": record.id,
                "court_name": record.court_name,
                "filing_number": record.filing_number,
                "retrieved_at": (
                    record.retrieval_timestamp.isoformat()
                    if record.retrieval_timestamp
                    else None
                ),
                "scoring_method": "provider_rank",
                "full_text_retrieved": False,
                "text_available": not record.has_metadata_only,
                "validation_warnings": list(record.validation_warnings),
            },
        )

    @staticmethod
    def _failure(
        error_kind: str,
        *,
        started: float,
        trace_id: str,
    ) -> AgentResult:
        """Report a failure without a record."""

        message = ERROR_MESSAGES.get(
            error_kind, ERROR_MESSAGES[ERROR_KIND_PROVIDER]
        )

        logger.warning(
            "The court register lookup failed.",
            extra={"error_kind": error_kind, "trace_id": trace_id},
        )

        return AgentResult(
            status=AgentStatus.FAILED,
            structured_data={
                "error_kind": error_kind,
                "error": message,
                "full_text_retrieved": False,
            },
            errors=[message],
            duration_ms=int((time.perf_counter() - started) * 1000),
        )


__all__ = [
    "ERROR_MESSAGES",
    "ECOURTS_AGENT_ID",
    "METADATA_ONLY_WARNING",
    "RETRIEVAL_METHOD",
    "TEXT_AVAILABILITY_NOTE",
    "ECourtsAgent",
]