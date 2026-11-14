"""API schemas for the case analysis report.

The shapes mirror what the case analysis page renders. Every list is
optional in the sense that an empty list is returned rather than a
fabricated entry, and a section that could not be established is simply
absent.
"""

from typing import Any, Dict, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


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

    language: str = Field(
        default="en",
        description="Preferred response language: en or hi",
    )

    top_k: int = Field(
        default=8,
        ge=1,
        le=20,
        description="Maximum number of legal sources to retrieve",
    )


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


class CaseAnalysisReportResponse(BaseModel):
    """The report the case analysis page renders."""

    model_config = ConfigDict(extra="forbid")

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