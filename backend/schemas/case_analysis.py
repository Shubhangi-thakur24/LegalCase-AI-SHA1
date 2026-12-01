"""API schemas for the case analysis report.

The shapes mirror what the case analysis page renders. Every list is
optional in the sense that an empty list is returned rather than a
fabricated entry, and a section that could not be established is simply
absent.
"""

import re
from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _check_http_url(url: Optional[str]) -> Optional[str]:
    if url is None:
        return None
    cleaned = url.strip()
    if not cleaned:
        return None
    if not re.match(r"^https?://[^\s/$.?#].[^\s]*$", cleaned, re.IGNORECASE):
        raise ValueError("URL must start with http:// or https:// and be a valid web address.")
    return cleaned


class CaseAnalysisRequest(BaseModel):
    """Request schema for starting a case analysis run."""

    model_config = ConfigDict(extra="forbid")

    document_ids: List[UUID] = Field(
        default_factory=list,
        max_length=50,
        description=(
            "Documents to analyze. When empty, every processed document "
            "in the case is analyzed."
        ),
    )

    query: Optional[str] = Field(
        default=None,
        max_length=4000,
        description=(
            "Optional focus for the retrieval stage, such as a specific "
            "issue to investigate."
        ),
    )

    language: Literal["en", "hi", "hinglish", "mixed"] = Field(
        default="en",
        description="Preferred response language: en, hi, hinglish, or mixed",
    )

    top_k: int = Field(
        default=8,
        ge=1,
        le=20,
        description="Maximum number of legal sources to retrieve",
    )

    @field_validator("query")
    @classmethod
    def _validate_non_empty_query(cls, query: Optional[str]) -> Optional[str]:
        if query is not None and not query.strip():
            raise ValueError("Query cannot be whitespace only.")
        return query.strip() if query is not None else None


class RelevantSectionResponse(BaseModel):
    """One legal provision identified for the case."""

    model_config = ConfigDict(extra="forbid")

    provision: str
    act: Optional[str] = None
    note: Optional[str] = None
    citation_id: Optional[str] = None


class AnalysisEvidenceResponse(BaseModel):
    """One passage the analysis relied on."""

    model_config = ConfigDict(extra="forbid")

    id: str
    document_id: Optional[str] = None
    document_name: Optional[str] = None
    page: Optional[int] = None
    paragraph: Optional[str] = None
    excerpt: str = ""
    label: Optional[str] = None


class SimilarCaseResponse(BaseModel):
    """One judgment that was retrieved as relevant to the case.

    The item reports what the retrieval returned. It is not a prediction
    of an outcome and it is not binding precedent.
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    court: Optional[str] = None
    date: Optional[str] = None
    citation: Optional[str] = None
    provisions: List[str] = Field(default_factory=list)
    relevance: Optional[float] = None
    source: Optional[str] = None
    url: Optional[str] = None
    reason: Optional[str] = None
    excerpt: Optional[str] = None
    comparison: Optional[Dict[str, Any]] = None

    @field_validator("url")
    @classmethod
    def _validate_url(cls, v: Optional[str]) -> Optional[str]:
        return _check_http_url(v)


class AnalysisCitationResponse(BaseModel):
    """One source reference the analysis made."""

    model_config = ConfigDict(extra="forbid")

    id: str
    kind: str = "evidence"
    label: str = ""
    document_id: Optional[str] = None
    document_name: Optional[str] = None
    page: Optional[int] = None
    paragraph: Optional[str] = None
    provision: Optional[str] = None
    excerpt: Optional[str] = None
    url: Optional[str] = None
    status: str = "valid"
    support_status: str = "not_evaluated"
    reason: Optional[str] = None

    @field_validator("url")
    @classmethod
    def _validate_url(cls, v: Optional[str]) -> Optional[str]:
        return _check_http_url(v)


class CaseAnalysisReportResponse(BaseModel):
    """The report the case analysis page renders."""

    model_config = ConfigDict(extra="ignore")

    case_id: str
    status: Literal["pending", "ready", "failed"]
    generated_at: Optional[str] = None

    summary: Optional[str] = None
    facts: List[str] = Field(default_factory=list)
    legal_issues: List[str] = Field(default_factory=list)
    relevant_sections: List[RelevantSectionResponse] = Field(default_factory=list)
    evidence: List[AnalysisEvidenceResponse] = Field(default_factory=list)
    similar_cases: List[SimilarCaseResponse] = Field(default_factory=list)
    reasoning: Optional[str] = None
    limitations: List[str] = Field(default_factory=list)
    sources: List[AnalysisCitationResponse] = Field(default_factory=list)

    confidence: Optional[float] = None
    confidence_source: Optional[str] = None
    agents: List[str] = Field(default_factory=list)

    failure_reason: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)

    # Dynamic LLM Analytical Intelligence
    document_title: Optional[str] = None
    document_reference: Optional[str] = None
    document_classification: Optional[Dict[str, Any]] = None
    overall_risk_score: Optional[int] = None
    overall_risk_level: Optional[Literal["high", "medium", "low"]] = None
    favorability_score: Optional[int] = None
    favorability_label: Optional[str] = None
    clause_distribution: Optional[Dict[str, int]] = None
    top_issues: List[Dict[str, Any]] = Field(default_factory=list)
    missing_checklist: List[Dict[str, Any]] = Field(default_factory=list)
    document_clauses: List[Dict[str, Any]] = Field(default_factory=list)
    statutory_provisions_with_confidence: List[Dict[str, Any]] = Field(default_factory=list)
    precedents_with_confidence: List[Dict[str, Any]] = Field(default_factory=list)
    legal_ner_entities: List[Dict[str, Any]] = Field(default_factory=list)
    drafting_suggestions: List[Dict[str, Any]] = Field(default_factory=list)
    proactive_suggestions: List[str] = Field(default_factory=list)
