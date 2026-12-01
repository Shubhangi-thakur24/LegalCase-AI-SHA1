from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class EvidenceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: Optional[str] = None
    source_id: Optional[str] = None
    document_id: Optional[str] = None
    page_number: Optional[int] = None
    paragraph_id: Optional[str] = None
    chunk_id: Optional[str] = None
    citation: Optional[str] = None
    excerpt: Optional[str] = None


class ComparisonFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dimension: str
    finding_type: str
    description: str
    target_evidence: list[EvidenceReference] = Field(default_factory=list)
    candidate_evidence: list[EvidenceReference] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class SimilarCaseComparison(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_case_id: Optional[str] = None
    candidate_case_id: Optional[str] = None
    candidate_title: Optional[str] = None
    retrieval_rank: Optional[int] = None
    retrieval_score: Optional[float] = None
    retrieval_method: Optional[str] = None
    factual_similarities: list[ComparisonFinding] = Field(default_factory=list)
    legal_issue_similarities: list[ComparisonFinding] = Field(default_factory=list)
    statutory_similarities: list[ComparisonFinding] = Field(default_factory=list)
    procedural_similarities: list[ComparisonFinding] = Field(default_factory=list)
    reasoning_comparisons: list[ComparisonFinding] = Field(default_factory=list)
    material_differences: list[ComparisonFinding] = Field(default_factory=list)
    evidence_coverage: str = "insufficient_evidence"
    overall_assessment: str = ""
    limitations: list[str] = Field(default_factory=list)
