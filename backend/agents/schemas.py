"""The typed contracts the agents exchange.

Everything an agent hands to another agent is described here. A result
carries what was actually produced: the evidence that supports it, the
sources that were cited, and the warnings that say what is missing. A
field is never filled with something that was not produced.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from backend.agent_orchestration.enums import (
    AgentStatus,
    SourceType,
    SupportStatus,
    VerificationStatus,
)


class AgentInput(BaseModel):
    """What an agent is asked to work on."""

    model_config = ConfigDict(extra="forbid")

    request_id: str
    workflow_id: str
    case_id: Optional[str] = None
    document_ids: list[str] = Field(default_factory=list)
    query: Optional[str] = None
    language: Optional[str] = None
    authorized_context: dict[str, Any] = Field(default_factory=dict)


class EvidenceItem(BaseModel):
    """A passage that supports a statement, with where it came from."""

    evidence_id: str
    source_id: str
    passage_text: str
    source_type: SourceType = SourceType.EXTRACTED_PASSAGE
    document_id: Optional[str] = None
    page_number: Optional[int] = None
    paragraph_reference: Optional[str] = None
    retrieval_method: str = "extraction"
    retrieval_rank: Optional[int] = None
    verification_status: VerificationStatus = VerificationStatus.NOT_APPLICABLE
    case_id: Optional[str] = None
    provenance: dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    """A source a statement points at."""

    citation_id: str
    source_ref: Optional[str] = None
    passage: Optional[str] = None
    source_type: SourceType = SourceType.EXTRACTED_PASSAGE
    document_id: Optional[str] = None
    page_number: Optional[int] = None
    paragraph_reference: Optional[str] = None
    source_url: Optional[str] = None
    status: VerificationStatus = VerificationStatus.UNVERIFIED
    support_status: SupportStatus = SupportStatus.NOT_EVALUATED
    reason: Optional[str] = None


class Claim(BaseModel):
    """A statement and the sources it rests on."""

    claim_text: str
    source_refs: list[str] = Field(default_factory=list)


class AnalysisSection(BaseModel):
    """One section of an analysis and the claims it contains."""

    items: list[Claim] = Field(default_factory=list)


class CaseAnalysis(BaseModel):
    """The structured result of a case analysis."""

    key_facts: AnalysisSection = Field(default_factory=AnalysisSection)
    issues: AnalysisSection = Field(default_factory=AnalysisSection)
    missing_information: AnalysisSection = Field(default_factory=AnalysisSection)
    arguments_or_observations: AnalysisSection = Field(
        default_factory=AnalysisSection
    )
    legal_provisions_and_judgments: AnalysisSection = Field(
        default_factory=AnalysisSection
    )
    source_linked_summary: dict[str, Any] = Field(default_factory=dict)
    confidence_and_evidence_quality: dict[str, Any] = Field(
        default_factory=dict
    )


class AgentResult(BaseModel):
    """What an agent reports back."""

    status: AgentStatus = AgentStatus.SUCCESS
    structured_data: dict[str, Any] = Field(default_factory=dict)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    analysis: Optional[CaseAnalysis] = None
    answer: Optional[str] = None
    completed_stages: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    duration_ms: Optional[int] = None


class WorkflowResult(AgentResult):
    """The result of a workflow that runs more than one agent."""


__all__ = [
    "AgentInput",
    "AgentResult",
    "AnalysisSection",
    "CaseAnalysis",
    "Citation",
    "Claim",
    "EvidenceItem",
    "WorkflowResult",
]