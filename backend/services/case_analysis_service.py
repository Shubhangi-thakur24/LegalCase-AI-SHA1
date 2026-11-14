"""Service that turns a workflow result into the analysis report.

The report is the contract the case analysis page renders. Every list
it carries comes from material the workflow actually produced. A section
that could not be established stays empty instead of being filled with
something that reads like a finding.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from backend.agent_orchestration.enums import SourceType
from backend.agent_orchestration.schemas import (
    CaseAnalysis,
    Citation,
    Claim,
    EvidenceItem,
    WorkflowResult,
)

EXCERPT_CHARS = 600
SUMMARY_CHARS = 4000

# The act is only recognised as a run of capitalised words, so a clause
# that follows the act is never swallowed into the act name.
_PROVISION_PATTERN = re.compile(
    r"(?P<provision>\b(?i:section|sec\.?|article|art\.?)\s*"
    r"[0-9]+[A-Za-z]?(?:\([0-9]+\))?)"
    r"(?:\s+(?i:of)\s+(?:the\s+)?(?P<act>[A-Z][A-Za-z0-9]*"
    r"(?:[\s\-]+(?:(?:of|and|the|for|in|on)[\s\-]+)?[A-Z][A-Za-z0-9]*){0,5}))?"
)

_CITATION_KINDS = {
    SourceType.UPLOADED_DOCUMENT: "evidence",
    SourceType.EXTRACTED_PASSAGE: "evidence",
    SourceType.LEGAL_PROVISION: "legal_source",
    SourceType.RETRIEVED_JUDGMENT: "retrieved_case",
    SourceType.RETRIEVED_CASE_RECORD: "retrieved_case",
    SourceType.KNOWLEDGE_GRAPH_ENTITY: "retrieved_case",
}


def split_provision(text: str) -> tuple[Optional[str], Optional[str]]:
    """Return the provision and the act named in a statement.

    A statement that does not name a provision returns no provision. The
    act is only reported when the text names one.
    """

    if not isinstance(text, str) or not text.strip():
        return None, None

    match = _PROVISION_PATTERN.search(text)

    if match is None:
        return None, None

    provision = match.group("provision").strip()
    act = match.group("act")

    if act:
        act = act.strip().rstrip(".,;:")

    return provision, act or None


def _claim_texts(
    section: Optional[Dict[str, Any]],
) -> List[str]:
    """Return the claim texts of one analysis section."""

    if not isinstance(section, dict):
        return []

    items = section.get("items") or []

    if not isinstance(items, list):
        return []

    texts: List[str] = []

    for item in items:
        if not isinstance(item, dict):
            continue

        text = item.get("claim_text")

        if isinstance(text, str) and text.strip():
            texts.append(text.strip())

    return texts


def build_evidence_payload(
    evidence: List[EvidenceItem],
    filenames: Dict[str, str],
) -> List[Dict[str, Any]]:
    """Map the validated evidence onto the report evidence items."""

    payload: List[Dict[str, Any]] = []

    for item in evidence:
        document_id = item.document_id

        payload.append(
            {
                "id": item.evidence_id,
                "document_id": document_id,
                "document_name": (
                    filenames.get(str(document_id)) if document_id else None
                ),
                "page": item.page_number,
                "paragraph": item.paragraph_reference,
                "excerpt": item.passage_text[:EXCERPT_CHARS],
                "label": item.source_id,
            }
        )

    return payload


def build_citation_payload(
    citations: List[Citation],
    filenames: Dict[str, str],
) -> List[Dict[str, Any]]:
    """Map the verified citations onto the report sources."""

    payload: List[Dict[str, Any]] = []

    for citation in citations:
        document_id = citation.document_id
        excerpt = citation.passage or ""

        provision, _ = split_provision(excerpt)

        payload.append(
            {
                "id": citation.citation_id,
                "kind": _CITATION_KINDS.get(
                    SourceType.EXTRACTED_PASSAGE, "evidence"
                ),
                "label": citation.source_ref or citation.citation_id,
                "document_id": document_id,
                "document_name": (
                    filenames.get(str(document_id)) if document_id else None
                ),
                "page": citation.page_number,
                "paragraph": citation.paragraph_reference,
                "provision": provision,
                "excerpt": excerpt[:EXCERPT_CHARS],
                "url": citation.source_url,
                "status": citation.status.value,
                "support_status": citation.support_status.value,
                "reason": citation.reason,
            }
        )

    return payload


def build_relevant_sections(
    section: Optional[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Map the legal provisions section onto the report provisions."""

    if not isinstance(section, dict):
        return []

    items = section.get("items") or []

    if not isinstance(items, list):
        return []

    relevant: List[Dict[str, Any]] = []

    for item in items:
        if not isinstance(item, dict):
            continue

        text = item.get("claim_text")

        if not isinstance(text, str) or not text.strip():
            continue

        provision, act = split_provision(text)

        relevant.append(
            {
                "provision": provision or text.strip(),
                "act": act,
                "note": text.strip(),
                "citation_id": (
                    item.get("source_refs")[0]
                    if isinstance(item.get("source_refs"), list)
                    and item.get("source_refs")
                    else None
                ),
            }
        )

    return relevant


SIMILAR_CASE_FIELDS = (
    "id",
    "title",
    "court",
    "date",
    "citation",
    "provisions",
    "relevance",
    "source",
    "url",
    "reason",
    "excerpt",
)

SIMILAR_CASE_REASON = "Retrieved by relevance to this case."


def _optional_text(value: Any) -> Optional[str]:
    """Return the value when it is a non empty string."""

    if isinstance(value, str) and value.strip():
        return value.strip()

    return None


def _optional_score(value: Any) -> Optional[float]:
    """Return the value when it is a finite number."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None

    score = float(value)

    if score != score or score in (float("inf"), float("-inf")):
        return None

    return score


def build_similar_cases(precedents: Any) -> List[Dict[str, Any]]:
    """Map retrieved precedents onto the similar cases of the report.

    Only what the retrieval returned is reported. A retrieval that
    returned nothing leaves the section empty rather than filling it
    with placeholders.
    """

    payload: List[Dict[str, Any]] = []

    for item in precedents or []:
        case_id = _optional_text(getattr(item, "case_id", None))
        title = _optional_text(getattr(item, "title", None))

        if not case_id or not title:
            continue

        excerpt = _optional_text(getattr(item, "supporting_text", None))

        payload.append(
            {
                "id": case_id,
                "title": title,
                "court": None,
                "date": None,
                "citation": _optional_text(getattr(item, "citation", None)),
                "provisions": [],
                "relevance": _optional_score(
                    getattr(item, "relevance_score", None)
                ),
                "source": None,
                "url": _optional_text(getattr(item, "source_url", None)),
                "reason": SIMILAR_CASE_REASON,
                "excerpt": (
                    excerpt[:EXCERPT_CHARS] if excerpt else None
                ),
            }
        )

    return payload


def similar_cases_from_payload(payload: Any) -> List[Dict[str, Any]]:
    """Return the similar cases carried by a stored report payload."""

    if not isinstance(payload, dict):
        return []

    items = payload.get("similar_cases")

    if not isinstance(items, list):
        return []

    return [
        {key: item[key] for key in SIMILAR_CASE_FIELDS if key in item}
        for item in items
        if isinstance(item, dict)
    ]


def build_report(
    *,
    case_id: str,
    result: WorkflowResult,
    filenames: Dict[str, str],
    similar_cases: Optional[List[Any]] = None,
    generated_at: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Build the report payload from a completed workflow result."""

    analysis: Optional[CaseAnalysis] = result.analysis
    sections: Dict[str, Any] = {}

    if analysis is not None:
        sections = analysis.model_dump()

    facts = _claim_texts(sections.get("key_facts"))
    legal_issues = _claim_texts(sections.get("issues"))
    limitations = _claim_texts(sections.get("missing_information"))
    observations = _claim_texts(sections.get("arguments_or_observations"))

    summary = None
    source_linked = sections.get("source_linked_summary")

    if isinstance(source_linked, dict):
        summary = source_linked.get("summary")

    if not summary:
        summary = result.answer

    if summary:
        summary = summary[:SUMMARY_CHARS]

    reasoning = None

    if observations:
        reasoning = "\n".join(f"- {item}" for item in observations)

    quality = sections.get("confidence_and_evidence_quality") or {}
    confidence = quality.get("confidence") if isinstance(quality, dict) else None
    confidence_source = (
        quality.get("confidence_source") if isinstance(quality, dict) else None
    )

    if generated_at is None:
        generated_at = datetime.now(timezone.utc)

    return {
        "case_id": str(case_id),
        "status": "ready",
        "generated_at": generated_at.isoformat(),
        "summary": summary,
        "facts": facts,
        "legal_issues": legal_issues,
        "relevant_sections": build_relevant_sections(
            sections.get("legal_provisions_and_judgments")
        ),
        "evidence": build_evidence_payload(result.evidence, filenames),
        "similar_cases": build_similar_cases(similar_cases),
        "reasoning": reasoning,
        "limitations": limitations,
        "sources": build_citation_payload(result.citations, filenames),
        "confidence": confidence,
        "confidence_source": confidence_source,
        "agents": list(result.completed_stages),
        "failure_reason": None,
        "warnings": list(result.warnings),
    }


def build_pending_report(case_id: str) -> Dict[str, Any]:
    """Build the report payload for a run that has not finished yet."""

    return {
        "case_id": str(case_id),
        "status": "pending",
        "generated_at": None,
        "summary": None,
        "facts": [],
        "legal_issues": [],
        "relevant_sections": [],
        "evidence": [],
        "similar_cases": [],
        "reasoning": None,
        "limitations": [],
        "sources": [],
        "confidence": None,
        "confidence_source": None,
        "agents": [],
        "failure_reason": None,
        "warnings": [],
    }


def build_failed_report(
    case_id: str,
    reason: str,
    warnings: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Build the report payload for a run that did not complete."""

    return {
        "case_id": str(case_id),
        "status": "failed",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": None,
        "facts": [],
        "legal_issues": [],
        "relevant_sections": [],
        "evidence": [],
        "similar_cases": [],
        "reasoning": None,
        "limitations": [],
        "sources": [],
        "confidence": None,
        "confidence_source": None,
        "agents": [],
        "failure_reason": reason,
        "warnings": list(warnings or []),
    }