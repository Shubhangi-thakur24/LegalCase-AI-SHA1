"""Filtering and ranking of the records the court register returns.

The register reports what it knows about a case: the court, the case
type, the years the case was filed and decided in, the sections that
were invoked, and how many orders and judgments exist. These helpers use
those fields and nothing else.

A filter that the register cannot enforce is reported as unsupported
rather than applied silently. A record that lacks a field is not
penalised for it, and a missing field is never filled in with a guess.
"""

from __future__ import annotations

from typing import Any, Optional

from backend.ecourts.schemas import CaseRecord

# The filters the register's own metadata can enforce.
SUPPORTED_FILTERS = ("court", "document_type", "date_from", "date_to")

# The filters a request may ask for that the register cannot enforce.
UNSUPPORTED_FILTERS = ("jurisdiction",)

# Weights of the deterministic relevance score. They order the records
# the register returned; they say nothing about legal authority.
_COURT_WEIGHT = 0.30
_DOCUMENT_TYPE_WEIGHT = 0.30
_DATE_WEIGHT = 0.20
_ACTIVITY_WEIGHT = 0.10
_ACT_WEIGHT = 0.10

# The maximum a single weight may contribute, so that a record cannot
# run away with the ranking on one field alone.
_MAX_FIELD_WEIGHT = 0.35


def _text(value: Any) -> str:
    return value.strip().lower() if isinstance(value, str) else ""


def _court_matches(record: CaseRecord, court: str) -> bool:
    """Return whether the record was filed at the requested court."""

    wanted = _text(court)

    if not wanted:
        return True

    names = [
        _text(record.court_name),
        _text(record.judicial_section),
        _text(record.bench_type),
    ]

    return any(name and (name == wanted or wanted in name) for name in names)


def _document_type_matches(record: CaseRecord, document_type: str) -> bool:
    """Return whether the record is of the requested case type."""

    wanted = _text(document_type)

    if not wanted:
        return True

    candidates = [
        _text(record.case_type),
        _text(record.case_category),
    ]

    return any(candidate and candidate == wanted for candidate in candidates)


def _record_year(record: CaseRecord) -> Optional[int]:
    """Return the year the record was decided in, else the year filed."""

    for value in (record.decision_year, record.filing_year):
        if isinstance(value, int) and not isinstance(value, bool):
            return value

    return None


def _in_date_range(record: CaseRecord, date_from: str, date_to: str) -> bool:
    """Return whether the record falls inside the requested years.

    A record whose year the register does not report is not treated as
    a match, because there is nothing to compare. The caller reports
    how many records were excluded for a missing year.
    """

    year = _record_year(record)

    if year is None:
        return False

    lower = _parse_year(date_from)
    upper = _parse_year(date_to)

    if lower is not None and year < lower:
        return False

    if upper is not None and year > upper:
        return False

    return True


def _parse_year(value: str) -> Optional[int]:
    """Return the year in a date string, if it holds one."""

    text = _text(value)

    if len(text) < 4:
        return None

    head = text[:4]

    if not head.isdigit():
        return None

    return int(head)


def apply_filters(
    records: list[CaseRecord],
    filters: dict[str, Any],
) -> tuple[list[CaseRecord], list[str], list[str]]:
    """Return the records that match, the applied filters and the warnings.

    The second element lists the filters that were applied. The third
    lists the warnings, which say what was dropped and why.
    """

    warnings: list[str] = []
    applied: list[str] = []

    court = _text(filters.get("court"))
    document_type = _text(filters.get("document_type"))
    date_from = _text(filters.get("date_from"))
    date_to = _text(filters.get("date_to"))

    for name in UNSUPPORTED_FILTERS:
        if filters.get(name):
            warnings.append(
                f"The filter '{name}' is not carried by the records the "
                "court register returns, so it was not applied."
            )

    if court:
        applied.append("court")

    if document_type:
        applied.append("document_type")

    if date_from:
        applied.append("date_from")

    if date_to:
        applied.append("date_to")

    if not applied:
        return list(records), applied, warnings

    kept: list[CaseRecord] = []
    missing_year = 0

    for record in records:
        if court and not _court_matches(record, court):
            continue

        if document_type and not _document_type_matches(
            record, document_type
        ):
            continue

        if (date_from or date_to) and not _in_date_range(
            record, date_from, date_to
        ):
            if _record_year(record) is None:
                missing_year += 1
            continue

        kept.append(record)

    dropped = len(records) - len(kept)

    if dropped:
        warnings.append(
            f"{dropped} record(s) were removed by the requested filter."
        )

    if missing_year:
        warnings.append(
            f"{missing_year} record(s) could not be compared with the "
            "requested date range because the register does not report a "
            "year for them."
        )

    return kept, applied, warnings


def relevance_score(
    record: CaseRecord,
    query: str,
    filters: dict[str, Any],
) -> float:
    """Return a deterministic relevance score for a record.

    The score is built from the metadata the register reports and from
    the query text. It orders the records; it does not say that a record
    is legally superior, and it is not a probability of correctness.
    """

    score = 0.0

    wanted_court = _text(filters.get("court"))
    court = _text(record.court_name)

    if wanted_court and court and (court == wanted_court or wanted_court in court):
        score += min(_COURT_WEIGHT, _MAX_FIELD_WEIGHT)

    wanted_type = _text(filters.get("document_type"))
    case_type = _text(record.case_type)

    if wanted_type and case_type and case_type == wanted_type:
        score += min(_DOCUMENT_TYPE_WEIGHT, _MAX_FIELD_WEIGHT)

    query_text = _text(query)
    query_tokens = set(query_text.split())

    if query_tokens:
        acts = {
            _text(act)
            for act in record.acts_and_sections
            if isinstance(act, str) and act.strip()
        }

        if acts:
            matched = acts & query_tokens

            if matched:
                score += min(
                    _ACT_WEIGHT * (len(matched) / len(acts)),
                    _MAX_FIELD_WEIGHT,
                )

        for value in (record.case_type, record.case_status, record.court_name):
            text = _text(value)

            if text and text in query_tokens:
                score += 0.02

    if record.has_judgments or record.has_orders:
        score += _ACTIVITY_WEIGHT

    if _record_year(record) is not None:
        score += _DATE_WEIGHT

    return round(score, 6)


def rank_records(
    records: list[CaseRecord],
    query: str,
    filters: dict[str, Any],
) -> list[tuple[int, CaseRecord, float]]:
    """Return the records ordered by relevance.

    The order is deterministic: records with the same score keep the
    order the register returned them in.
    """

    scored = [
        (index, record, relevance_score(record, query, filters))
        for index, record in enumerate(records)
    ]

    scored.sort(key=lambda item: (-item[2], item[0]))

    return scored


__all__ = [
    "SUPPORTED_FILTERS",
    "UNSUPPORTED_FILTERS",
    "apply_filters",
    "rank_records",
    "relevance_score",
]
