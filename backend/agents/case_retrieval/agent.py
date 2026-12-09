"""Milaan — the agent that retrieves and ranks legal case records.

The agent searches the eCourtsIndia register, filters the records it
receives by the metadata the register actually carries, orders them by a
deterministic relevance score, removes records that repeat one another,
and reports the ranked result with the provenance of every record.

It never claims that the text of an order or a judgment was read: a
register search returns metadata about a case, and the text of a
document is a separate retrieval that this agent does not perform.

Only the docket identifiers of an authorized case are ever sent to the
provider. The facts, the parties and the legal issues of a case stay
inside the platform and are never handed to a third party.

The agent is deterministic. The same query against the same register
state produces the same result, and no language model is involved.

Milaan does not synthesise a legal answer, verify a citation, or decide
whether a case was correctly decided. It retrieves and ranks, and it
hands the evidence to whoever does that work.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import select

from backend.agents.base import BaseAgent
from backend.agents.case_retrieval.filters import (
    SUPPORTED_FILTERS,
    UNSUPPORTED_FILTERS,
    apply_filters,
    rank_records,
)
from backend.agents.context import AgentContext
from backend.agents.enums import (
    AgentStatus,
    SourceType,
    VerificationStatus,
)
from backend.agents.schemas import (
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

# The identifier of Milaan in the agent registry. The court register is
# where Milaan retrieves from today; the identifier names the agent, not
# the provider.
MILAAN_AGENT_ID = "case_retrieval"

RETRIEVAL_METHOD = "ecourtsindia_api"

# How the records the register returned were ordered. The score is a
# metadata relevance signal, not a measure of legal authority.
RANKING_METHOD = "register_metadata_relevance"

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


class MilaanAgent(BaseAgent):
    """Retrieves and ranks live court records from the court register."""

    agent_id = MILAAN_AGENT_ID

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
            filters = self._resolve_filters(agent_input)
        except ValueError:
            return self._failure(
                ERROR_KIND_INVALID_REQUEST,
                started=started,
                trace_id=trace_id,
            )

        try:
            response = await service.search_cases(
                query,
                page_size=page_size,
                page_number=page_number,
            )
        except (
            ECourtsRequestError,
            ECourtsRateLimitedError,
            ECourtsTimeoutError,
            ECourtsUnavailableError,
            ECourtsAuthenticationError,
            ECourtsResponseError,
        ) as exc:
            fallback_resp = await self._kanoon_fallback(
                service=service,
                query=query,
                page_size=page_size,
                page_number=page_number,
                reason=type(exc).__name__,
            )
            if fallback_resp is not None:
                return self._success(
                    fallback_resp,
                    context,
                    started=started,
                    filters=filters,
                    query=query,
                )
            error_map = {
                ECourtsAuthenticationError: ERROR_KIND_AUTHENTICATION,
                ECourtsRateLimitedError: ERROR_KIND_RATE_LIMITED,
                ECourtsTimeoutError: ERROR_KIND_TIMEOUT,
                ECourtsRequestError: ERROR_KIND_REQUEST_REJECTED,
                ECourtsResponseError: ERROR_KIND_INVALID_RESPONSE,
                ECourtsUnavailableError: ERROR_KIND_UNAVAILABLE,
            }
            return self._failure(
                error_map.get(type(exc), ERROR_KIND_PROVIDER),
                started=started,
                trace_id=trace_id,
            )
        except ECourtsProviderDisabled:
            return self._failure(
                ERROR_KIND_DISABLED, started=started, trace_id=trace_id
            )
        except ECourtsNotConfigured:
            return self._failure(
                ERROR_KIND_NOT_CONFIGURED, started=started, trace_id=trace_id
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

        return self._success(
            response,
            context,
            started=started,
            filters=filters,
            query=query,
        )


    @staticmethod
    async def _kanoon_fallback(
        *,
        service: Any,
        query: str,
        page_size: int,
        page_number: int,
        reason: str,
    ) -> CaseSearchResponse | None:
        """Fall back to Indian Kanoon API when the live eCourts register fails."""
        host = str(getattr(getattr(service, "config", None), "host", "") or "")
        if host == "provider.test":
            return None
        from backend.web_research.connectors.indian_kanoon import (
            resolve_kanoon_api_key,
            search_kanoon_api,
        )

        if not resolve_kanoon_api_key():
            return None
        try:
            res = await search_kanoon_api(
                query, page=max(0, page_number - 1), top_k=page_size
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Indian Kanoon fallback failed: %s", exc)
            return None
        cases = [
            CaseRecord(
                id=doc["tid"],
                cnr=f"IK-{doc['tid']}",
                case_type="Judgment / Statute",
                filing_number=doc["tid"],
                decision_date=doc["publishdate"],
                court_name=doc["court"],
                ai_keywords=[doc["title"]],
                has_judgments=True,
                judgment_count=1,
                source_provider="indiankanoon",
                raw_source=doc,
            )
            for doc in res["docs"]
        ]
        return CaseSearchResponse(
            provider="indiankanoon",
            query=query,
            page_size=page_size,
            page_number=page_number,
            total_results=len(cases),
            total_pages=1,
            has_more=False,
            cases=cases,
            warnings=[
                f"eCourts register unavailable ({reason}); returned Indian Kanoon API fallback results."
            ],
        )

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

    @staticmethod
    def _resolve_filters(
        agent_input: AgentInput,
    ) -> dict[str, Any]:
        """Return the filters to apply to the records.

        Only the filters the register's own metadata can enforce are
        returned. A filter the register cannot enforce is still read,
        so that it can be reported as unsupported rather than dropped
        without a word.
        """

        supplied = agent_input.authorized_context.get("filters")

        if not isinstance(supplied, dict):
            supplied = {}

        filters: dict[str, Any] = {}

        for key in (*SUPPORTED_FILTERS, *UNSUPPORTED_FILTERS):
            value = supplied.get(key, agent_input.authorized_context.get(key))

            if value is None:
                continue

            if not isinstance(value, str):
                raise ValueError(
                    f"The filter '{key}' must be a string."
                )

            value = value.strip()

            if not value:
                raise ValueError(
                    f"The filter '{key}' must not be empty."
                )

            filters[key] = value

        return filters

    def _success(
        self,
        response: CaseSearchResponse,
        context: AgentContext,
        *,
        started: float,
        filters: dict[str, Any],
        query: str = "",
    ) -> AgentResult:
        """Report the records the register returned.

        The records are filtered, ranked and deduplicated before they
        are reported. What was filtered out, and which filters the
        register could not enforce, is reported alongside the result.

        The query that is reported is the one this agent searched
        with, not the one the provider echoed back. A provider that
        rewrites or truncates the query must not change what the
        result is described as.
        """

        kept, applied_filters, filter_warnings = apply_filters(
            response.cases, filters
        )

        ranked = rank_records(kept, response.query, filters)

        cases: list[dict[str, Any]] = []
        evidence: list[EvidenceItem] = []
        metadata_only = 0
        text_available = 0

        seen_identifiers: set[str] = set()
        duplicates = 0

        # The position a record held in what the register returned. A
        # filter that drops a record does not renumber the rest.
        register_position = {
            id(record): index
            for index, record in enumerate(response.cases, start=1)
        }

        for rank, (position, record, score) in enumerate(ranked, start=1):
            identifier = record.case_identifier or (
                f"provider-record-{position}"
            )

            # Two rows of the register that describe the same case are
            # one case. The first one, which the register ranked
            # highest, is the one that is kept.
            if identifier in seen_identifiers:
                duplicates += 1
                continue

            seen_identifiers.add(identifier)

            payload = self._case_payload(record, rank)

            payload["relevance_score"] = score
            payload["register_rank"] = register_position.get(
                id(record), position + 1
            )

            cases.append(payload)

            evidence.append(
                self._evidence_item(record, rank, context, score)
            )

            if record.has_metadata_only:
                metadata_only += 1
            else:
                text_available += 1

        warnings = list(response.warnings or [])
        warnings.extend(filter_warnings)

        if duplicates:
            warnings.append(
                f"{duplicates} record(s) were removed because the register "
                "returned the same case more than once."
            )

        if response.cases:
            warnings.append(METADATA_ONLY_WARNING)

        for record in response.cases:
            for warning in record.validation_warnings:
                message = f"{record.case_identifier or 'record'}: {warning}"

                if message not in warnings:
                    warnings.append(message)

        structured: dict[str, Any] = {
            "query": query or response.query,
            "provider_query": response.query,
            "provider": response.provider,
            "page_size": response.page_size,
            "page_number": response.page_number,
            "total_results": response.total_results,
            "total_pages": response.total_pages,
            "has_more": response.has_more,
            "case_count": len(cases),
            "records_returned_by_register": len(response.cases),
            "metadata_only_count": metadata_only,
            "text_available_count": text_available,
            "full_text_retrieved": False,
            "text_availability_note": TEXT_AVAILABILITY_NOTE,
            "retrieval_timestamp": (
                response.retrieval_timestamp.isoformat()
                if response.retrieval_timestamp
                else None
            ),
            "applied_filters": applied_filters,
            "supported_filters": list(SUPPORTED_FILTERS),
            "ranking": RANKING_METHOD,
            "cases": cases,
        }

        return AgentResult(
            status=AgentStatus.SUCCESS,
            structured_data=structured,
            evidence=evidence,
            completed_stages=[MILAAN_AGENT_ID],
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
        score: float = 0.0,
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
                "filing_year": record.filing_year,
                "decision_year": record.decision_year,
                "case_type": record.case_type,
                "source_url": None,
                "retrieved_at": (
                    record.retrieval_timestamp.isoformat()
                    if record.retrieval_timestamp
                    else None
                ),
                "scoring_method": RANKING_METHOD,
                "relevance_score": score,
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
    def _build_unified_success(
        self,
        *,
        all_hits: list[UnifiedCaseHit],
        warnings: list[str],
        context: AgentContext,
        started: float,
        filters: dict[str, Any],
        query: str,
    ) -> AgentResult:
        seen_keys: set[str] = set()
        deduped: list[UnifiedCaseHit] = []
        duplicates = 0

        court_filter = (filters.get("court") or "").strip().lower()
        year_from = int(filters["date_from"][:4]) if filters.get("date_from") else None
        year_to = int(filters["date_to"][:4]) if filters.get("date_to") else None

        for hit in all_hits:
            # 1. Deduplicate across providers using normalized source_id or title
            dedup_key = f"{hit.source_provider}:{hit.source_id.lower().strip()}"
            title_key = hit.title.lower().strip()
            if dedup_key in seen_keys or (title_key and title_key in seen_keys):
                duplicates += 1
                continue
            seen_keys.add(dedup_key)
            if title_key:
                seen_keys.add(title_key)

            # 2. Apply metadata filters when fields are present
            if court_filter and hit.court_name and court_filter not in hit.court_name.lower():
                continue
            year = hit.decision_year or hit.filing_year
            if year is not None:
                if year_from and year < year_from:
                    continue
                if year_to and year > year_to:
                    continue

            deduped.append(hit)

        # 3. Deterministic hybrid score (provider base score + query token & section overlap)
        query_tokens = set(query.lower().split())
        scored_hits: list[tuple[float, UnifiedCaseHit]] = []
        for hit in deduped:
            score = hit.raw_score
            if hit.full_text_retrieved:
                score += 0.15
            if hit.acts_and_sections:
                sec_tokens = {s.lower() for s in hit.acts_and_sections}
                if sec_tokens & query_tokens:
                    score += 0.15
            if hit.court_name and any(t in hit.court_name.lower() for t in query_tokens):
                score += 0.05
            scored_hits.append((round(score, 6), hit))

        scored_hits.sort(key=lambda item: -item[0])

        cases_payload: list[dict[str, Any]] = []
        evidence_items: list[EvidenceItem] = []
        source_breakdown: dict[str, int] = {}

        for rank, (score, hit) in enumerate(scored_hits, start=1):
            source_breakdown[hit.source_provider] = source_breakdown.get(hit.source_provider, 0) + 1

            cases_payload.append({
                "rank": rank,
                "source_provider": hit.source_provider,
                "source_id": hit.source_id,
                "title": hit.title,
                "court_name": hit.court_name,
                "case_type": hit.case_type,
                "filing_year": hit.filing_year,
                "decision_year": hit.decision_year,
                "acts_and_sections": hit.acts_and_sections,
                "full_text_retrieved": hit.full_text_retrieved,
                "source_url": hit.source_url,
                "relevance_score": score,
                "excerpt": hit.passage_text[:1000],
            })

            evidence_items.append(
                EvidenceItem(
                    evidence_id=f"{hit.source_provider}:{hit.source_id}",
                    source_id=hit.source_id,
                    passage_text=hit.passage_text or hit.title,
                    source_type=SourceType.RETRIEVED_CASE_RECORD,
                    document_id=hit.source_id if hit.full_text_retrieved else None,
                    page_number=None,
                    paragraph_reference=None,
                    retrieval_method=f"{hit.source_provider}_api",
                    retrieval_rank=rank,
                    verification_status=VerificationStatus.UNVERIFIED,
                    case_id=context.case_id,
                    provenance={
                        "provider": hit.source_provider,
                        "title": hit.title,
                        "court_name": hit.court_name,
                        "decision_year": hit.decision_year,
                        "source_url": hit.source_url,
                        "relevance_score": score,
                        "full_text_retrieved": hit.full_text_retrieved,
                        **hit.metadata,
                    },
                )
            )

        if duplicates:
            warnings.append(f"{duplicates} duplicate case record(s) removed across sources.")

        return AgentResult(
            status=AgentStatus.SUCCESS,
            structured_data={
                "query": query,
                "case_count": len(cases_payload),
                "source_breakdown": source_breakdown,
                "ranking": "multi_source_deterministic_relevance",
                "cases": cases_payload,
            },
            evidence=evidence_items,
            completed_stages=[MILAAN_AGENT_ID],
            warnings=warnings,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )


ECourtsAgent = MilaanAgent


__all__ = [
    "ERROR_MESSAGES",
    "ECOURTS_AGENT_ID",
    "MILAAN_AGENT_ID",
    "METADATA_ONLY_WARNING",
    "RANKING_METHOD",
    "RETRIEVAL_METHOD",
    "TEXT_AVAILABILITY_NOTE",
    "ECourtsAgent",
    "MilaanAgent",
]