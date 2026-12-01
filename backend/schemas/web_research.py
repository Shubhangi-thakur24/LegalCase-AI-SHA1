"""Schemas for the live web research API."""

from __future__ import annotations

import re
from typing import Any, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def validate_http_url(url: str | None) -> str | None:
    if url is None:
        return None
    cleaned = url.strip()
    if not cleaned:
        return None
    if not re.match(r"^https?://[^\s/$.?#].[^\s]*$", cleaned, re.IGNORECASE):
        raise ValueError("URL must start with http:// or https:// and be a valid web address.")
    return cleaned


class WebResearchRequest(BaseModel):
    """A live web research request."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=1, max_length=4000)
    case_id: Optional[UUID] = Field(default=None, description="Optional case ID to scope the research.")
    language: str = Field(default="en", max_length=10, pattern=r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]+)?$")
    top_k: int = Field(default=8, ge=1, le=20)
    document_ids: Optional[list[UUID | str]] = Field(default=None, max_length=50)
    filters: Optional[dict[str, Any]] = None
    search_sources: Optional[list[str]] = Field(default=None, max_length=8)

    @field_validator("query")
    @classmethod
    def _validate_non_empty_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Query cannot be blank.")
        return cleaned


class KGBuildRequest(BaseModel):
    """Request schema for building knowledge graph entries scoped to an authorized case."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=1, max_length=4000)
    case_id: UUID = Field(description="Authorized case ID to scope the knowledge graph build.")
    language: str = Field(default="en", max_length=10, pattern=r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]+)?$")
    top_k: int = Field(default=8, ge=1, le=20)

    @field_validator("query")
    @classmethod
    def _validate_non_empty_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Query cannot be blank.")
        return cleaned


# --- Statutory Comparator Schemas ---

class StatuteComparisonRequest(BaseModel):
    """Request to compare a statutory provision with its counterpart."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    statute: str = Field(min_length=1, max_length=20, description="Statute code (IPC, CrPC, IEA, BNS, BNSS, BSA, Constitution)")
    section: str = Field(min_length=1, max_length=50, description="Section number (e.g., 302, 103(1))")
    language: str = Field(default="en", max_length=10, pattern=r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]+)?$")
    fetch_live: bool = Field(default=False, description="Fetch live data from eCourts API")

    @field_validator("statute")
    @classmethod
    def _validate_statute(cls, value: str) -> str:
        allowed = {"IPC", "CRPC", "CPC", "IEA", "EVIDENCE", "BNS", "BNSS", "BSA", "CONSTITUTION"}
        if value.strip().upper() not in allowed:
            raise ValueError(f"Statute must be one of: {', '.join(allowed)}")
        return value.strip().upper()


class StatuteComparisonResponse(BaseModel):
    """Structured comparison between old and new provisions."""

    model_config = ConfigDict(extra="forbid")

    source_statute: str
    source_section: str
    target_statute: str
    target_section: str
    old_provision: Optional[dict[str, Any]] = None
    new_provision: Optional[dict[str, Any]] = None
    equivalence_level: str = "unknown"  # near_identical | close | modified | new_offence
    key_changes: list[str] = Field(default_factory=list)
    official_reference_url: Optional[str] = None


class StatuteSearchRequest(BaseModel):
    """Search crosswalk by keyword."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=1, max_length=200)
    language: str = Field(default="en", max_length=10)
    limit: int = Field(default=10, ge=1, le=20)


# --- Citation Verifier Schemas ---

class CitationVerificationRequest(BaseModel):
    """Request to verify citations in a draft/pleading."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    text: str = Field(min_length=1, max_length=50000, description="Draft/pleading text to audit")
    language: str = Field(default="en", max_length=10, pattern=r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]+)?$")

    @field_validator("text")
    @classmethod
    def _validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Text cannot be blank.")
        return cleaned


class CitationAuditItemResponse(BaseModel):
    """Per-citation audit result."""

    model_config = ConfigDict(extra="forbid")

    original_text: str
    citation_type: str  # case_law, statutory, constitutional
    canonical_citation: Optional[str] = None
    status: str  # verified_with_order | record_found_no_order_text | unverified_citation
    court: Optional[str] = None
    year: Optional[int] = None
    has_order_text: bool = False
    order_url: Optional[str] = None
    verification_details: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class CitationAuditReportResponse(BaseModel):
    """Complete audit report for a draft/pleading."""

    model_config = ConfigDict(extra="forbid")

    total_citations: int = 0
    verified_with_order: int = 0
    record_found_no_order: int = 0
    unverified: int = 0
    citations: list[CitationAuditItemResponse] = Field(default_factory=list)
    summary: str = ""


# --- Research Notebook Schemas ---

class ResearchPinType(str):
    STATUTE = "statute"
    JUDGMENT = "judgment"
    COMPARISON = "comparison"
    NOTE = "note"


class LegalIssueCategory(str):
    CRIMINAL = "criminal"
    CIVIL = "civil"
    CONSTITUTIONAL = "constitutional"
    FAMILY = "family"
    PROPERTY = "property"
    CORPORATE = "corporate"
    ARBITRATION = "arbitration"
    TAX = "tax"
    OTHER = "other"


class ResearchPinCreateRequest(BaseModel):
    """Create a new research pin."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    pin_type: str = Field(pattern=r"^(statute|judgment|comparison|note)$")
    title: str = Field(min_length=1, max_length=200)
    content: dict[str, Any] = Field(description="Full authority content as JSON")
    legal_issue: Optional[str] = Field(default=None, max_length=200)
    category: str = Field(default="other", pattern=r"^(criminal|civil|constitutional|family|property|corporate|arbitration|tax|other)$")
    language: str = Field(default="en", max_length=10)
    tags: list[str] = Field(default_factory=list, max_length=10)


class ResearchPinResponse(BaseModel):
    """A pinned authority in the case research notebook."""

    model_config = ConfigDict(extra="forbid")

    id: str
    case_id: str
    pin_type: str
    title: str
    content: dict[str, Any]
    legal_issue: Optional[str] = None
    category: str
    language: str
    created_at: str
    updated_at: str
    pinned_by: str
    tags: list[str] = Field(default_factory=list)


class PleadingParagraphRequest(BaseModel):
    """Generate a pleading paragraph from pinned authorities."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    legal_issue: str = Field(min_length=1, max_length=200)
    language: str = Field(default="en", max_length=10)


class PleadingParagraphResponse(BaseModel):
    """Generated court-ready pleading paragraph."""

    model_config = ConfigDict(extra="forbid")

    id: str
    case_id: str
    title: str
    content: str
    language: str
    legal_issue: Optional[str] = None
    source_pin_ids: list[str] = Field(default_factory=list)
    created_at: str
    generated_by: str


class ResearchNotebookExportRequest(BaseModel):
    """Export the research notebook."""

    model_config = ConfigDict(extra="forbid")

    format: str = Field(default="json", pattern=r"^(json|markdown|docx)$")
    language: str = Field(default="en", max_length=10)


class RecommendedArticle(BaseModel):
    """A recommended Bare Act section, Constitution Article, or judicial precedent to read."""

    id: Optional[str] = None
    title: str
    statute: Optional[str] = None
    section: Optional[str] = None
    article: Optional[str] = None
    provision: Optional[str] = None
    excerpt: str = ""
    court_or_source: str = "eCourts Statute Book"
    source: str = "eCourts Statute Book"
    url: Optional[str] = None
    relevance_score: float = 0.0
    full_text: str = ""
    official_reference_url: Optional[str] = None
    authority_type: Literal["statute", "supreme_court", "high_court", "gazette", "ecourts_order"] = "statute"
    old_law_mapping: Optional[str] = None
    doc_id: Optional[str] = None
    source_classification: Optional[str] = None
    retrieval_status: Optional[str] = None
    availability_message: Optional[str] = None
    page_count: Optional[int] = None
    mime_type: Optional[str] = None
    resolved_document_url: Optional[str] = None
    reader_url: Optional[str] = None
    file_url: Optional[str] = None
    has_readable_document: bool = False
    has_original_file: bool = False

    @field_validator("url", "official_reference_url")
    @classmethod
    def _validate_urls(cls, value: str | None) -> str | None:
        return validate_http_url(value)


class SaveResearchDocumentRequest(BaseModel):
    """Payload to save retrieved Bare Act section or judgment to active case documents."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=500)
    full_text: str = Field(min_length=1)
    official_reference_url: Optional[str] = Field(default=None, max_length=2000)
    authority_type: Literal["statute", "supreme_court", "high_court", "gazette", "ecourts_order"] = "statute"
    old_law_mapping: Optional[str] = None
    doc_id: Optional[str] = None
    source_classification: Optional[str] = None
    retrieval_status: Optional[str] = None
    availability_message: Optional[str] = None
    page_count: Optional[int] = None
    mime_type: Optional[str] = None
    resolved_document_url: Optional[str] = None
    reader_url: Optional[str] = None
    file_url: Optional[str] = None
    has_readable_document: bool = False
    has_original_file: bool = False

    @field_validator("official_reference_url")
    @classmethod
    def _validate_official_url(cls, value: str | None) -> str | None:
        return validate_http_url(value)


class StandaloneResearchRequest(BaseModel):
    """Standalone live agentic legal research request."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=1, max_length=4000)
    language: str = Field(default="en", max_length=10)
    case_id: Optional[UUID] = Field(default=None)
    top_k: int = Field(default=8, ge=1, le=20)
    type: Optional[str] = None


class WebResearchSource(BaseModel):
    """A source returned by web research."""

    id: str
    label: str
    kind: str
    document_id: Optional[str] = None
    page: Optional[int] = None
    excerpt: str = ""
    url: Optional[str] = Field(default=None, max_length=2000)
    retrieval_method: Optional[str] = None
    publication_date: Optional[str] = None
    linked_entities: list[str] = Field(default_factory=list)
    status: str = "unverified"
    support_status: str = "not_evaluated"
    reason: Optional[str] = None
    title: Optional[str] = None
    court: Optional[str] = None
    score: Optional[float] = None
    search_score: Optional[float] = None
    authority_class: Optional[str] = None
    section: Optional[str] = None
    act: Optional[str] = None
    citation_ref: Optional[str] = None
    full_text: str = ""
    official_reference_url: Optional[str] = Field(default=None, max_length=2000)
    authority_type: Literal["statute", "supreme_court", "high_court", "gazette", "ecourts_order"] = "statute"
    old_law_mapping: Optional[str] = None
    doc_id: Optional[str] = None
    source_classification: Optional[str] = None
    retrieval_status: Optional[str] = None
    availability_message: Optional[str] = None
    page_count: Optional[int] = None
    mime_type: Optional[str] = None
    resolved_document_url: Optional[str] = None
    reader_url: Optional[str] = None
    file_url: Optional[str] = None
    has_readable_document: bool = False
    has_original_file: bool = False

    @field_validator("url", "official_reference_url")
    @classmethod
    def _validate_url(cls, value: str | None) -> str | None:
        return validate_http_url(value)


class WebResearchResponse(BaseModel):
    """The live web research response."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    request_id: str
    query: str
    language: str
    status: str
    outcome: str
    user_message: Optional[str] = None
    answer: Optional[str] = None
    short_answer: Optional[str] = None
    legal_principles: Optional[str] = None
    supporting_sources: Optional[str] = None
    conflicts_and_gaps: Optional[str] = None
    limitations: Optional[str] = None
    sources: list[WebResearchSource] = Field(default_factory=list)
    verified_citations: list[dict[str, Any]] = Field(default_factory=list)
    statutory_crosswalk: list[dict[str, Any]] = Field(default_factory=list)
    evidence_count: int = 0
    retrieval: dict[str, Any] = Field(default_factory=dict)
    events: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    statute_comparison: Optional[StatuteComparisonResponse] = None
    citation_audit: Optional[CitationAuditReportResponse] = None
    recommended_articles: list[RecommendedArticle] = Field(default_factory=list)
    suggested_queries: list[str] = Field(default_factory=list)
