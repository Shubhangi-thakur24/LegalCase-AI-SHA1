from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any, Dict, List, Optional
import operator

from pydantic import BaseModel, Field
from typing_extensions import TypedDict

from backend.agents.enums import (
    AgentName,
    AgentStatus,
    ConfidenceLevel,
    SourceType,
    SupportStatus,
    VerificationStatus,
    WorkflowIntent,
)


class Citation(BaseModel):
    citation_id: str
    source_ref: Optional[str] = None
    source_type: SourceType = SourceType.CASE_DOCUMENT
    passage: Optional[str] = None
    document_id: Optional[str] = None
    page_number: Optional[int] = None
    paragraph_reference: Optional[str] = None
    page_no: Optional[int] = None
    para_no: Optional[int] = None
    language: str = "en"
    source_url: Optional[str] = None
    url: Optional[str] = None
    retrieval_method: Optional[str] = None
    linked_entities: List[str] = Field(default_factory=list)
    verified: bool = False
    status: VerificationStatus = VerificationStatus.UNVERIFIED
    verification_status: VerificationStatus = VerificationStatus.PENDING
    support_status: SupportStatus = SupportStatus.NOT_EVALUATED
    reason: Optional[str] = None
    title: Optional[str] = None
    authority_class: Optional[str] = None
    publication_date: Optional[str] = None
    search_score: Optional[float] = None
    doc_id: Optional[str] = None
    source_classification: Optional[str] = None
    retrieval_status: Optional[str] = None
    availability_message: Optional[str] = None
    page_count: Optional[int] = None
    mime_type: Optional[str] = None
    resolved_document_url: Optional[str] = None
    reader_url: Optional[str] = None
    file_url: Optional[str] = None
    court: Optional[str] = None
    citation_number: Optional[str] = None


class EvidenceItem(BaseModel):
    evidence_id: str = ""
    source_id: str = ""
    source_ref: str = ""
    passage_text: str = ""
    source_type: SourceType = SourceType.CASE_DOCUMENT
    content: str = ""
    score: float = 0.0
    document_id: Optional[str] = None
    page_number: Optional[int] = None
    paragraph_reference: Optional[str] = None
    retrieval_method: str = "extraction"
    retrieval_rank: Optional[int] = None
    verification_status: VerificationStatus = VerificationStatus.NOT_APPLICABLE
    case_id: Optional[str] = None
    provenance: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Claim(BaseModel):
    claim_id: str = ""
    statement: str
    support_status: SupportStatus = SupportStatus.SUPPORTED
    citations: List[Citation] = Field(default_factory=list)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class AnalysisSection(BaseModel):
    title: str
    content: str
    claims: List[Claim] = Field(default_factory=list)
    citations: List[Citation] = Field(default_factory=list)


class CaseAnalysis(BaseModel):
    case_id: Optional[str] = None
    summary: str = ""
    sections: List[AnalysisSection] = Field(default_factory=list)
    applicable_statutes: List[str] = Field(default_factory=list)
    precedents: List[Citation] = Field(default_factory=list)


class AgentInput(BaseModel):
    request_id: Optional[str] = None
    workflow_id: Optional[str] = None
    document_ids: List[str] = Field(default_factory=list)
    query: Optional[str] = None
    authorized_context: Dict[str, Any] = Field(default_factory=dict)
    language: Optional[str] = "en"
    case_id: Optional[str] = None
    user_id: Optional[str] = None


class AgentResult(BaseModel):
    status: AgentStatus = AgentStatus.SUCCESS
    structured_data: Dict[str, Any] = Field(default_factory=dict)
    evidence: List[Any] = Field(default_factory=list)
    citations: List[Citation] = Field(default_factory=list)
    answer: Optional[str] = None
    completed_stages: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    duration_ms: int = 0


class WorkflowResult(AgentResult):
    pass


# --- Extended Explainability & Graph State Schemas ---

class CitationRef(BaseModel):
    source_id: str = Field(..., description="Document ID, Statute Section, or Case Citation")
    title: str
    page_no: Optional[int] = None
    para_no: Optional[int] = None
    language: str = Field(default="en", description="'hi' or 'en'")
    excerpt: str = Field(..., description="Exact verbatim quote backing the claim")
    url: Optional[str] = None
    verified: bool = False


class ExplainabilityTrace(BaseModel):
    agent: AgentName
    reasoning_steps: List[str] = Field(default_factory=list)
    citations: List[CitationRef] = Field(default_factory=list)
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0)
    missing_evidence: List[str] = Field(default_factory=list)
    latency_ms: float = 0.0


class AgentRequest(BaseModel):
    request_id: str
    case_id: Optional[str] = None
    user_id: str
    intent: WorkflowIntent
    query: str = ""
    language: str = Field(default="en", description="Preferred output language: 'en' or 'hi'")
    document_ids: List[str] = Field(default_factory=list)
    payload: Dict[str, Any] = Field(default_factory=dict)


class OrchestratorState(TypedDict, total=False):
    request: AgentRequest
    route_plan: List[AgentName]
    current_step_index: int
    agent_outputs: Annotated[List[AgentResult], operator.add]
    citations: Annotated[List[CitationRef], operator.add]
    warnings: Annotated[List[str], operator.add]
    final_response: Dict[str, Any]
    error: Optional[str]
    retry_count: int
