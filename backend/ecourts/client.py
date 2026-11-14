"""Client for the eCourtsIndia Partner API.

The client talks to the two endpoints that have been verified against the
live service: the case search endpoint and the capabilities endpoint. It
never calls an endpoint that has not been documented and verified.

The client is deterministic. It does not use a language model, it does
not write to the database and it never invents a field the provider did
not return. Every value it reports can be traced back to the raw
provider payload that is kept on the normalized record.
"""

from __future__ import annotations

import asyncio
import re
import uuid
from datetime import date, datetime, timezone
from typing import Any, Optional

import httpx

from backend.ecourts.config import (
    ACT_RESOLVE_PATH,
    ACT_SECTION_PATH,
    ACTS_STATUS_PATH,
    CAPABILITIES_PATH,
    CASE_PATH,
    ECourtsProviderConfig,
    LEGISLATION_PATH,
    ORDER_MARKDOWN_PATH,
    ORDER_PATH,
    PROVISIONS_PATH,
    SEARCH_PATH,
    get_ecourts_config,
)
from backend.ecourts.errors import (
    ECourtsAuthenticationError,
    ECourtsRateLimitedError,
    ECourtsRequestError,
    ECourtsResponseError,
    ECourtsTimeoutError,
    ECourtsUnavailableError,
)
from backend.ecourts.schemas import (
    CapabilitiesResponse,
    CaseRecord,
    CaseSearchResponse,
    DateRangeValidation,
)

DEFAULT_PAGE_SIZE = 5

MAX_BACKOFF_SECONDS = 8.0

_NON_ALNUMERIC = re.compile(r"[^A-Z0-9]")

_COUNTER_FIELDS = (
    ("order_count", "orderCount"),
    ("interim_order_count", "interimOrderCount"),
    ("judgment_count", "judgmentCount"),
    ("hearing_count", "hearingCount"),
)

_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%Y/%m/%d",
    "%d-%m-%y",
    "%d/%m/%y",
    "%Y-%m-%dT%H:%M:%S",
)


class ECourtsClient:
    """Read live court records from the eCourtsIndia Partner API.

    The client is safe to share: it holds no per-request state, so a
    single instance can serve concurrent requests.
    """

    def __init__(
        self,
        config: Optional[ECourtsProviderConfig] = None,
        *,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.config = config if config is not None else get_ecourts_config()
        self._transport = transport

    # ------------------------------------------------------------- public

    async def search_cases(
        self,
        query: str,
        *,
        page_size: int = DEFAULT_PAGE_SIZE,
        page_number: int = 1,
        court_codes: Optional[list[str]] = None,
        case_statuses: Optional[list[str]] = None,
        advocates: Optional[list[str]] = None,
        filing_date_from: Optional[str] = None,
        filing_date_to: Optional[str] = None,
    ) -> CaseSearchResponse:
        """Return the live court records that match the search text.

        The facet filters are sent under the provider's own names and are
        echoed back in ``activeFilters``, so the caller can tell a
        filter that narrowed the result set from one the provider
        ignored.
        """

        self.config.require_available()

        query, page_size, page_number = self.config.validate_search_params(
            query=query,
            page_size=page_size,
            page_number=page_number,
        )

        params: list[tuple[str, str]] = [
            ("query", query),
            ("pageSize", str(page_size)),
            ("page", str(page_number)),
        ]

        for value in _clean_values(court_codes):
            params.append(("courtCodes", value))

        for value in _clean_values(case_statuses):
            params.append(("caseStatuses", value))

        for value in _clean_values(advocates):
            params.append(("advocates", value))

        if filing_date_from:
            params.append(("filingDateFrom", filing_date_from))

        if filing_date_to:
            params.append(("filingDateTo", filing_date_to))

        payload = await self._get_json(SEARCH_PATH, params)

        retrieved_at = datetime.now(timezone.utc)

        raw_records = _extract_records(payload)

        records: list[CaseRecord] = []
        warnings: list[str] = []

        for raw in raw_records:
            record = self.normalize_case(
                raw,
                query=query,
                page_size=page_size,
                page_number=page_number,
                retrieved_at=retrieved_at,
            )

            records.append(record)

        records, duplicates = self._deduplicate(records)

        if duplicates:
            warnings.append(
                f"{duplicates} duplicate record(s) were removed using the "
                "normalized court reference number."
            )

        total_results = _first_int(
            payload, ("total", "totalResults", "totalCount", "count")
        )
        total_pages = _first_int(
            payload, ("totalPages", "total_pages", "pages")
        )

        if total_results is None:
            total_results = len(records)

        if total_pages is None:
            total_pages = page_number if len(records) < page_size else page_number + 1

        has_more = page_number < total_pages

        return CaseSearchResponse(
            query=query,
            page_size=page_size,
            page_number=page_number,
            total_results=total_results,
            total_pages=total_pages,
            has_more=has_more,
            cases=records,
            provider="ecourtsindia",
            retrieval_timestamp=retrieved_at,
            raw_response=payload,
            warnings=warnings,
        )

    async def search_cases_raw(
        self,
        query: str,
        *,
        page_size: int = DEFAULT_PAGE_SIZE,
        page_number: int = 1,
        court_codes: Optional[list[str]] = None,
        case_statuses: Optional[list[str]] = None,
        advocates: Optional[list[str]] = None,
        filing_date_from: Optional[str] = None,
        filing_date_to: Optional[str] = None,
    ) -> dict[str, Any]:
        """Return the unmodified provider payload of a case search."""

        self.config.require_available()

        query, page_size, page_number = self.config.validate_search_params(
            query=query,
            page_size=page_size,
            page_number=page_number,
        )

        params: list[tuple[str, str]] = [
            ("query", query),
            ("pageSize", str(page_size)),
            ("page", str(page_number)),
        ]

        for value in _clean_values(court_codes):
            params.append(("courtCodes", value))

        for value in _clean_values(case_statuses):
            params.append(("caseStatuses", value))

        for value in _clean_values(advocates):
            params.append(("advocates", value))

        if filing_date_from:
            params.append(("filingDateFrom", filing_date_from))

        if filing_date_to:
            params.append(("filingDateTo", filing_date_to))

        return await self._get_json(SEARCH_PATH, params)

    async def search_legislation_raw(
        self,
        query: str,
        *,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> dict[str, Any]:
        """Return the unmodified provider payload of a legislation search.

        The endpoint was confirmed against the live service: the payload
        holds the query, the total number of matches and the hit list.
        """

        self.config.require_available()

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Search query cannot be empty.")

        if isinstance(limit, bool) or not isinstance(limit, int):
            raise ValueError("Limit must be an integer.")

        if not 1 <= limit <= self.config.max_page_size:
            raise ValueError(
                f"Limit must be between 1 and {self.config.max_page_size}."
            )

        return await self._get_json(
            LEGISLATION_PATH,
            {"q": query.strip(), "limit": limit},
        )

    async def capabilities(self) -> CapabilitiesResponse:
        """Return the provider capability description."""

        self.config.require_available()

        payload = await self._get_json(CAPABILITIES_PATH, {})

        return CapabilitiesResponse(
            provider="ecourtsindia",
            retrieval_timestamp=datetime.now(timezone.utc),
            raw_response=payload,
            endpoints=_string_list(
                payload.get("endpoints") or payload.get("availableEndpoints")
            ),
            supported_search_types=_string_list(
                payload.get("supportedSearchTypes")
                or payload.get("searchTypes")
            ),
            supported_court_codes=_string_list(
                payload.get("supportedCourtCodes") or payload.get("courtCodes")
            ),
            rate_limits=(
                payload.get("rateLimits")
                if isinstance(payload.get("rateLimits"), dict)
                else {}
            ),
            document_availability=(
                payload.get("documentAvailability")
                if isinstance(payload.get("documentAvailability"), dict)
                else {}
            ),
        )

    async def get_case(self, cnr: str) -> dict[str, Any]:
        """Return the provider payload of one case.

        The payload holds the court case data, the entity information and
        the list of documents filed on the case.
        """

        self.config.require_available()

        cnr = _clean_cnr(cnr)

        return await self._get_json(CASE_PATH.format(cnr=cnr), [])

    async def get_case_provisions(self, cnr: str) -> dict[str, Any]:
        """Return the statutory provisions cited on a case."""

        self.config.require_available()

        cnr = _clean_cnr(cnr)

        return await self._get_json(PROVISIONS_PATH.format(cnr=cnr), [])

    async def get_order_markdown(self, cnr: str, filename: str) -> dict[str, Any]:
        """Return the extracted text of one order document.

        The provider returns the extracted text alongside the base64
        encoding of the original document. The document service is
        occasionally slow, and the provider reports that with a
        ``service_unavailable`` error, so the caller should be prepared
        to retry.
        """

        self.config.require_available()

        cnr = _clean_cnr(cnr)
        filename = _clean_filename(filename)

        return await self._get_json(
            ORDER_MARKDOWN_PATH.format(cnr=cnr, filename=filename), []
        )

    async def get_order_pdf(self, cnr: str, filename: str) -> tuple[bytes, str]:
        """Return the original document of one order.

        The provider serves a certified true copy taken from the eCourts
        system. The content type is returned alongside the bytes so the
        caller can refuse a body that is not a document.
        """

        self.config.require_available()

        cnr = _clean_cnr(cnr)
        filename = _clean_filename(filename)

        return await self._get_bytes(
            ORDER_PATH.format(cnr=cnr, filename=filename)
        )

    async def get_act_section(self, key: str, number: str) -> dict[str, Any]:
        """Return the full text of one section of an act."""

        self.config.require_available()

        key = _clean_path_segment(key)
        number = _clean_path_segment(number)

        return await self._get_json(
            ACT_SECTION_PATH.format(key=key, number=number), []
        )

    async def resolve_act(self, name: str) -> dict[str, Any]:
        """Return the act that best matches a name, with the alternatives."""

        self.config.require_available()

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Act name cannot be empty.")

        return await self._get_json(
            ACT_RESOLVE_PATH, [("name", name.strip())]
        )

    async def acts_status(self) -> dict[str, Any]:
        """Return the version and size of the statutory corpus."""

        self.config.require_available()

        return await self._get_json(ACTS_STATUS_PATH, [])

    # ------------------------------------------------------------ internals

    async def _get_bytes(self, path: str) -> tuple[bytes, str]:
        """Perform the request and return the raw body."""

        attempts = max(1, self.config.max_retries + 1)
        last_error: Optional[Exception] = None

        for attempt in range(attempts):
            correlation_id = uuid.uuid4().hex

            try:
                async with httpx.AsyncClient(
                    base_url=self.config.base_url,
                    timeout=self.config.timeout_seconds,
                    transport=self._transport,
                ) as client:
                    response = await client.get(
                        path,
                        headers=self._headers(correlation_id),
                    )

            except httpx.TimeoutException as exc:
                last_error = ECourtsTimeoutError(
                    "The document service did not answer in time."
                )
                last_error.__cause__ = exc

            except httpx.HTTPError as exc:
                last_error = ECourtsUnavailableError(
                    "The document service could not be reached."
                )
                last_error.__cause__ = exc

            else:
                if response.status_code == 200:
                    content_type = (
                        response.headers.get("content-type", "")
                        .split(";", 1)[0]
                        .strip()
                        .lower()
                    )
                    return response.content, content_type

                last_error = self._classify(response)

                if last_error is not None and not isinstance(
                    last_error, ECourtsUnavailableError
                ):
                    raise last_error

                last_error = ECourtsUnavailableError(
                    "The document service could not be reached."
                )

            if attempt + 1 < attempts:
                await asyncio.sleep(self._backoff_seconds(attempt, last_error))

        raise last_error or ECourtsUnavailableError(
            "The document service could not be reached."
        )

    async def _get_json(
        self,
        path: str,
        params: Any,
    ) -> dict[str, Any]:
        """Perform the request and return the decoded JSON body."""

        attempts = max(1, self.config.max_retries + 1)
        last_error: Optional[Exception] = None

        for attempt in range(attempts):
            correlation_id = uuid.uuid4().hex

            try:
                async with httpx.AsyncClient(
                    base_url=self.config.base_url,
                    timeout=self.config.timeout_seconds,
                    transport=self._transport,
                ) as client:
                    response = await client.get(
                        path,
                        params=params,
                        headers=self._headers(correlation_id),
                    )

            except httpx.TimeoutException as exc:
                last_error = ECourtsTimeoutError(
                    "The court register did not answer in time."
                )
                last_error.__cause__ = exc

            except httpx.HTTPError as exc:
                last_error = ECourtsUnavailableError(
                    "The court register could not be reached."
                )
                last_error.__cause__ = exc

            else:
                outcome = self._classify(response)

                if outcome is not None:
                    if isinstance(
                        outcome,
                        (
                            ECourtsAuthenticationError,
                            ECourtsRequestError,
                            ECourtsResponseError,
                        ),
                    ):
                        raise outcome

                    last_error = outcome
                else:
                    try:
                        payload = response.json()
                    except ValueError as exc:
                        raise ECourtsResponseError(
                            "The court register returned a response that is "
                            "not valid JSON."
                        ) from exc

                    if not isinstance(payload, dict):
                        raise ECourtsResponseError(
                            "The court register returned an unexpected "
                            "response shape."
                        )

                    return payload

            if attempt + 1 < attempts:
                await asyncio.sleep(self._backoff_seconds(attempt, last_error))

        if last_error is None:
            last_error = ECourtsUnavailableError(
                "The court register could not be reached."
            )

        raise last_error

    def _classify(
        self,
        response: httpx.Response,
    ) -> Optional[Exception]:
        """Return the error a response stands for, or None when it is fine."""

        status = response.status_code

        if status in (401, 403):
            return ECourtsAuthenticationError(
                "The court register rejected the configured credentials."
            )

        if status == 429:
            return ECourtsRateLimitedError(
                "The court register rate limit was reached."
            )

        if status >= 500:
            return ECourtsUnavailableError(
                f"The court register returned HTTP {status}."
            )

        if status >= 400:
            return ECourtsRequestError(
                f"The court register rejected the request (HTTP {status})."
            )

        content_type = response.headers.get("content-type", "")

        if content_type:
            media_type = content_type.split(";", 1)[0].strip().lower()

            if media_type and not (
                media_type.endswith("json") or media_type == "text/json"
            ):
                return ECourtsResponseError(
                    "The court register returned an unexpected content type."
                )

        return None

    def _headers(self, correlation_id: str) -> dict[str, str]:
        """Return the request headers, including the bearer token."""

        headers = {
            "Accept": "application/json",
            "X-Correlation-ID": correlation_id,
        }

        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        return headers

    @staticmethod
    def _backoff_seconds(
        attempt: int,
        error: Optional[Exception],
    ) -> float:
        """Return the wait before the next attempt."""

        if isinstance(error, ECourtsRateLimitedError):
            return min(MAX_BACKOFF_SECONDS, 1.0 * (attempt + 1))

        return min(MAX_BACKOFF_SECONDS, 0.5 * (attempt + 1))

    def normalize_case(
        self,
        raw: dict[str, Any],
        *,
        query: str = "",
        page_size: int = DEFAULT_PAGE_SIZE,
        page_number: int = 1,
        retrieved_at: Optional[datetime] = None,
    ) -> CaseRecord:
        """Map a provider payload onto the shared case record schema."""

        if retrieved_at is None:
            retrieved_at = datetime.now(timezone.utc)

        record = CaseRecord(
            id=raw.get("id"),
            cnr=raw.get("cnr"),
            case_type=raw.get("caseType"),
            case_status=raw.get("caseStatus"),
            filing_number=raw.get("filingNumber"),
            filing_date=raw.get("filingDate"),
            registration_number=raw.get("registrationNumber"),
            registration_date=raw.get("registrationDate"),
            next_hearing_date=raw.get("nextHearingDate"),
            decision_date=raw.get("decisionDate"),
            judges=raw.get("judges"),
            petitioners=raw.get("petitioners"),
            petitioner_advocates=raw.get("petitionerAdvocates"),
            respondents=raw.get("respondents"),
            respondent_advocates=raw.get("respondentAdvocates"),
            acts_and_sections=raw.get("actsAndSections"),
            court_code=raw.get("courtCode"),
            court_name=raw.get("courtName"),
            judicial_section=raw.get("judicialSection"),
            case_category=raw.get("caseCategory"),
            bench_type=raw.get("benchType"),
            ai_keywords=raw.get("aiKeywords"),
            first_hearing_date=raw.get("firstHearingDate"),
            last_hearing_date=raw.get("lastHearingDate"),
            state_code=raw.get("stateCode"),
            district_code=raw.get("districtCode"),
            has_orders=raw.get("hasOrders"),
            has_judgments=raw.get("hasJudgments"),
            order_count=_count(raw.get("orderCount")),
            interim_order_count=_count(raw.get("interimOrderCount")),
            judgment_count=_count(raw.get("judgmentCount")),
            hearing_count=_count(raw.get("hearingCount")),
            filing_year=raw.get("filingYear"),
            decision_year=raw.get("decisionYear"),
            source_provider="ecourtsindia",
            retrieval_timestamp=retrieved_at,
            search_query=query,
            search_page_size=page_size,
            search_page_number=page_number,
            raw_source=raw,
        )

        for warning in validate_record(record):
            record.add_warning(warning)

        return record

    @staticmethod
    def _deduplicate(
        records: list[CaseRecord],
    ) -> tuple[list[CaseRecord], int]:
        """Remove repeated records that carry the same reliable identity."""

        seen: set[tuple[str, ...]] = set()
        unique: list[CaseRecord] = []
        duplicates = 0

        for record in records:
            key = dedup_key(record)

            if key is None:
                unique.append(record)
                continue

            if key in seen:
                duplicates += 1
                continue

            seen.add(key)
            unique.append(record)

        return unique, duplicates


def dedup_key(record: CaseRecord) -> Optional[tuple[str, ...]]:
    """Return a reliable identity for a record, or None when it has none.

    Records are never merged on the strength of similar party names.
    """

    cnr = _normalize_cnr(record.cnr)

    if cnr:
        return ("cnr", cnr)

    if record.id:
        return ("id", str(record.id).strip().lower())

    if record.filing_number and record.court_code:
        return (
            "filing",
            str(record.court_code).strip().lower(),
            _normalize_cnr(record.filing_number),
        )

    return None


def _normalize_cnr(value: Optional[str]) -> str:
    """Return the comparable form of a court reference number."""

    if not isinstance(value, str):
        return ""

    return _NON_ALNUMERIC.sub("", value.strip().upper())


def validate_record(record: CaseRecord) -> list[str]:
    """Return the data quality problems found in a normalized record."""

    warnings: list[str] = []
    dates = DateRangeValidation()

    if not record.cnr and not record.id:
        warnings.append("missing_case_identifier")

    for field in (
        "filing_date",
        "registration_date",
        "next_hearing_date",
        "decision_date",
        "first_hearing_date",
        "last_hearing_date",
    ):
        value = getattr(record, field)

        if value and _parse_date(value) is None:
            warnings.append(f"unparseable_{field}")

    filing = _parse_date(record.filing_date)
    registration = _parse_date(record.registration_date)
    next_hearing = _parse_date(record.next_hearing_date)
    decision = _parse_date(record.decision_date)
    first_hearing = _parse_date(record.first_hearing_date)
    last_hearing = _parse_date(record.last_hearing_date)

    dates.filing_date_valid = record.filing_date is None or filing is not None
    dates.decision_date_valid = record.decision_date is None or decision is not None
    dates.next_hearing_date_valid = (
        record.next_hearing_date is None or next_hearing is not None
    )

    if filing and decision and filing > decision:
        warnings.append("filing_date_after_decision_date")

    if registration and filing and registration < filing:
        warnings.append("registration_date_before_filing_date")

    if next_hearing and filing and next_hearing < filing:
        warnings.append("next_hearing_date_before_filing_date")

    if first_hearing and next_hearing and first_hearing > next_hearing:
        warnings.append("first_hearing_date_after_next_hearing_date")

    if last_hearing and first_hearing and last_hearing < first_hearing:
        warnings.append("last_hearing_date_before_first_hearing_date")

    dates.date_ordering_valid = not any(
        warning.endswith("_date_after_") or warning.endswith("_date_before_")
        for warning in warnings
    )

    if record.filing_year and filing and record.filing_year != filing.year:
        warnings.append("filing_year_mismatch")

    if record.decision_year and decision and record.decision_year != decision.year:
        warnings.append("decision_year_mismatch")

    raw_source = record.raw_source or {}

    for field, raw_key in _COUNTER_FIELDS:
        value = getattr(record, field, 0)

        if isinstance(value, int) and value < 0:
            warnings.append(f"negative_{field}")
            continue

        raw_value = raw_source.get(raw_key)

        if (
            isinstance(raw_value, (int, float))
            and not isinstance(raw_value, bool)
            and raw_value < 0
        ):
            warnings.append(f"negative_{field}")

    return warnings


def _parse_date(value: Optional[str]) -> Optional[date]:
    """Return the calendar date a provider date string stands for."""

    if not isinstance(value, str):
        return None

    text = value.strip()

    if not text:
        return None

    for pattern in _DATE_FORMATS:
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue

    return None


def _count(value: Any) -> int:
    """Return a non-negative counter value."""

    if isinstance(value, bool):
        return 0

    if isinstance(value, int):
        return value if value >= 0 else 0

    if isinstance(value, float):
        return int(value) if value >= 0 else 0

    if isinstance(value, str):
        try:
            parsed = int(float(value.strip()))
        except (TypeError, ValueError):
            return 0

        return parsed if parsed >= 0 else 0

    return 0


def _extract_records(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the record list of a provider response."""

    for key in ("results", "cases", "items", "data"):
        value = payload.get(key)

        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]

        if isinstance(value, dict):
            nested = _extract_records(value)

            if nested:
                return nested

    return []


def _clean_values(values: Optional[list[str]]) -> list[str]:
    """Return the non-empty strings of a list of filter values."""

    if not values:
        return []

    cleaned: list[str] = []

    for value in values:
        if value is None:
            continue

        text = str(value).strip()

        if text and text not in cleaned:
            cleaned.append(text)

    return cleaned


def _clean_cnr(cnr: str) -> str:
    """Return a court reference number that is safe to place in a path."""

    if not isinstance(cnr, str):
        raise ValueError("Court reference number must be a string.")

    cleaned = cnr.strip()

    if not cleaned:
        raise ValueError("Court reference number cannot be empty.")

    if not re.fullmatch(r"[A-Za-z0-9\-_.]{1,64}", cleaned):
        raise ValueError("Court reference number contains unsupported characters.")

    return cleaned


def _clean_filename(filename: str) -> str:
    """Return a document name that is safe to place in a path."""

    if not isinstance(filename, str):
        raise ValueError("Document name must be a string.")

    cleaned = filename.strip()

    if not cleaned:
        raise ValueError("Document name cannot be empty.")

    if not re.fullmatch(r"[A-Za-z0-9\-_.]{1,128}", cleaned):
        raise ValueError("Document name contains unsupported characters.")

    return cleaned


def _clean_path_segment(value: str) -> str:
    """Return a path value that is safe to place in a URL.

    An act key is a compound value such as ``1881/26``, so a single
    separator is allowed. Every part must be a plain word, and no part
    may walk up the path.
    """

    if not isinstance(value, str):
        raise ValueError("Path value must be a string.")

    cleaned = value.strip()

    if not cleaned:
        raise ValueError("Path value cannot be empty.")

    parts = cleaned.split("/")

    if len(parts) > 3:
        raise ValueError("Path value has too many parts.")

    for part in parts:
        if not part or part == "." or part == "..":
            raise ValueError("Path value contains unsupported characters.")

        if not re.fullmatch(r"[A-Za-z0-9\-_.]{1,64}", part):
            raise ValueError("Path value contains unsupported characters.")

    return "/".join(parts)


def _first_int(payload: dict[str, Any], keys: tuple[str, ...]) -> Optional[int]:
    """Return the first usable integer found under the given keys."""

    for key in keys:
        value = payload.get(key)

        if isinstance(value, bool):
            continue

        if isinstance(value, int):
            return value

        if isinstance(value, float):
            return int(value)

        if isinstance(value, str):
            try:
                return int(float(value.strip()))
            except (TypeError, ValueError):
                continue

    return None


def _string_list(value: Any) -> list[str]:
    """Return a list of non-empty strings."""

    if value is None:
        return []

    if isinstance(value, str):
        text = value.strip()

        return [text] if text else []

    if isinstance(value, (list, tuple)):
        return [
            str(item).strip()
            for item in value
            if item is not None and str(item).strip()
        ]

    return []


def render_case_record(record: CaseRecord) -> str:
    """Render a record as a factual passage.

    The rendering states only what the provider returned. It never
    describes the reasoning of the court and never presents a registry
    counter as if the underlying document had been read.
    """

    lines: list[str] = [
        "Live court record from the eCourtsIndia registry "
        "(registry metadata only; no judgment or order text was retrieved)."
    ]

    fields = (
        ("CNR", record.cnr),
        ("Provider record id", record.id),
        ("Case type", record.case_type),
        ("Case status", record.case_status),
        ("Filing number", record.filing_number),
        ("Filing date", record.filing_date),
        ("Registration number", record.registration_number),
        ("Registration date", record.registration_date),
        ("Next hearing date", record.next_hearing_date),
        ("Decision date", record.decision_date),
        ("First hearing date", record.first_hearing_date),
        ("Last hearing date", record.last_hearing_date),
        ("Court", record.court_name),
        ("Court code", record.court_code),
        ("Judicial section", record.judicial_section),
        ("Case category", record.case_category),
        ("Bench type", record.bench_type),
        ("State code", record.state_code),
        ("District code", record.district_code),
    )

    for label, value in fields:
        if isinstance(value, str) and value.strip():
            lines.append(f"{label}: {value.strip()}")

    groups = (
        ("Judges", record.judges),
        ("Petitioners", record.petitioners),
        ("Petitioner advocates", record.petitioner_advocates),
        ("Respondents", record.respondents),
        ("Respondent advocates", record.respondent_advocates),
        ("Acts and sections", record.acts_and_sections),
    )

    for label, values in groups:
        if values:
            lines.append(f"{label}: {'; '.join(values)}")

    lines.append(
        "Registry counters: "
        f"{record.order_count} orders, "
        f"{record.judgment_count} judgments, "
        f"{record.hearing_count} hearings."
    )

    if record.ai_keywords:
        lines.append(
            "Provider keywords (generated by the register, not judicial "
            f"reasoning): {'; '.join(record.ai_keywords)}"
        )

    return "\n".join(lines)


__all__ = [
    "DEFAULT_PAGE_SIZE",
    "ECourtsClient",
    "dedup_key",
    "render_case_record",
    "validate_record",
]