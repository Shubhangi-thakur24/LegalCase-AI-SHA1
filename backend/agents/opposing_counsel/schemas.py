from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class EvidenceRef(BaseModel):
    model_config = ConfigDict(extra="ignore")
    source_id: Optional[str] = None
    document_id: Optional[str] = None
    page_number: Optional[int] = None
    paragraph_id: Optional[str] = None
    chunk_id: Optional[str] = None
    citation: Optional[str] = None
    excerpt: Optional[str] = None
    verification_status: Optional[str] = None


class OpposingArgument(BaseModel):
    model_config = ConfigDict(extra="ignore")
    argument_id: str
    issue_id: Optional[str] = None
    title: str
    position: str
    argument_summary: str
    premises: list[str] = Field(default_factory=list)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)
    authority_refs: list[str] = Field(default_factory=list)
    counterpoint: Optional[str] = None
    assumptions: list[str] = Field(default_factory=list)
    information_gaps: list[str] = Field(default_factory=list)
    verification_status: str = "requires_verification"
    uncertainty_notes: list[str] = Field(default_factory=list)


class OpposingCounselResult(BaseModel):
    model_config = ConfigDict(extra="ignore")
    case_id: Optional[str] = None
    round_number: int = 1
    ai_side: str = "respondent"
    challenged_position: str
    rebuttal_speech: str = ""
    arguments: list[OpposingArgument] = Field(default_factory=list)
    overall_limitations: list[str] = Field(default_factory=list)
    unverified_issues: list[str] = Field(default_factory=list)
    output_language: str = "en"