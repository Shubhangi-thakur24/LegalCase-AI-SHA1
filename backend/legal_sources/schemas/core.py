"""Shared schemas for the official legal content explorer.

The explorer is built on three ideas that this module makes explicit:

* A source is described, not hard-coded. Every source carries its own
  capabilities, permissions and limits, so a new portal is added by
  registering it rather than by changing the retrieval code.
* A record always says where it came from. A result is either an
  official-source record, a third-party provider record, or a document
  the user uploaded. The three are never presented as the same thing.
* A record never claims more than it has. A metadata-only result is
  reported as metadata-only, and a legal status is only marked verified
  when dated, authoritative evidence supports it.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SourceType(str, Enum):
    """The kind of legal material a source publishes."""

    LEGISLATION = "legislation"
    JUDGMENT = "judgment"
    COURT_ORDER = "court_order"
    GAZETTE_NOTIFICATION = "gazette_notification"
    RULES = "rules"
    REGULATION = "regulation"
    OTHER = "other"


class ProviderClass(str, Enum):
    """Who publishes the material a source returns.

    ``OFFICIAL_SOURCE`` is a government portal operated by the public
    authority itself. ``THIRD_PARTY_PROVIDER`` is a commercial service
    that redistributes official material. ``LOCAL_UPLOAD`` is material
    the user supplied.
    """

    OFFICIAL_SOURCE = "official_source"
    THIRD_PARTY_PROVIDER = "third_party_provider"
    LOCAL_UPLOAD = "local_upload"


class DiscoveryMethod(str, Enum):
    """How a source can be reached without breaching its terms."""

    DOCUMENTED_API = "documented_api"
    PERMITTED_HTML = "permitted_html"
    OFFICIAL_DOWNLOAD = "official_download"
    MANUAL_EXTERNAL_LINK = "manual_external_link"


class ContentAccess(str, Enum):
    """How much of a document the explorer may reproduce."""

    METADATA_ONLY = "metadata_only"
    FULL_TEXT_READABLE = "full_text_readable"
    RESTRICTED = "restricted"


class LegalStatus(str, Enum):
    """The current legal standing of an instrument or provision."""

    CURRENT_STATUS_VERIFIED = "CURRENT_STATUS_VERIFIED"
    HISTORICAL = "HISTORICAL"
    AMENDED = "AMENDED"
    SUPERSEDED = "SUPERSEDED"
    REPEALED = "REPEALED"
    PENDING_VERIFICATION = "PENDING_VERIFICATION"
    UNKNOWN = "UNKNOWN"


class ImportState(str, Enum):
    """The states an imported document moves through.

    The list is deliberately explicit. A successful metadata search is
    never reported as a successful full-text fetch, and a document that
    could not be ingested is never reported as indexed.
    """

    METADATA_AVAILABLE = "METADATA_AVAILABLE"
    SOURCE_DOCUMENT_AVAILABLE = "SOURCE_DOCUMENT_AVAILABLE"
    READ_ONLINE = "READ_ONLINE"
    LOCALLY_IMPORTED = "LOCALLY_IMPORTED"
    TEXT_EXTRACTION_COMPLETE = "TEXT_EXTRACTION_COMPLETE"
    OCR_REQUIRED = "OCR_REQUIRED"
    INDEXED_IN_VECTOR_SEARCH = "INDEXED_IN_VECTOR_SEARCH"
    ADDED_TO_KNOWLEDGE_GRAPH = "ADDED_TO_KNOWLEDGE_GRAPH"
    IMPORT_FAILED = "IMPORT_FAILED"
    IMPORT_RESTRICTED = "IMPORT_RESTRICTED"


class HealthStatus(str, Enum):
    """The last known condition of a source."""

    UNKNOWN = "UNKNOWN"
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNAVAILABLE = "UNAVAILABLE"
    DISABLED = "DISABLED"
    NOT_CONFIGURED = "NOT_CONFIGURED"


class SourceDescriptor(BaseModel):
    """The registered description of one legal source."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(min_length=2, max_length=64)
    display_name: str = Field(min_length=2, max_length=200)
    provider_class: ProviderClass
    upstream_authority: Optional[str] = Field(default=None, max_length=200)
    base_url: str = Field(min_length=8, max_length=500)
    permitted_url_prefixes: list[str] = Field(default_factory=list)
    source_types: list[SourceType] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=lambda: ["en", "hi"])
    discovery_methods: list[DiscoveryMethod] = Field(default_factory=list)
    content_access: ContentAccess = ContentAccess.METADATA_ONLY
    permits_full_text_reading: bool = False
    permits_local_reproduction: bool = False
    permits_indexing: bool = False
    permits_redistribution: bool = False
    verified_endpoints: list[str] = Field(default_factory=list)
    official_search_url_template: Optional[str] = Field(default=None, max_length=500)
    max_page_size: int = Field(default=10, ge=1, le=100)
    max_page_number: int = Field(default=20, ge=1, le=200)
    requests_per_minute: int = Field(default=30, ge=1, le=600)
    request_timeout_seconds: float = Field(default=20.0, gt=0, le=120)
    attribution: str = Field(min_length=2, max_length=400)
    notes: str = Field(default="", max_length=2000)
    env_enabled_var: Optional[str] = Field(default=None, max_length=100)


class SourceHealth(BaseModel):
    """The live condition of a registered source."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    status: HealthStatus = HealthStatus.UNKNOWN
    enabled: bool = False
    configured: bool = False
    last_successful_verification: Optional[datetime] = None
    last_checked_at: Optional[datetime] = None
    error: Optional[str] = None
    detail: str = ""


class SearchFilters(BaseModel):
    """The filters a source is asked to honour.

    Every field is optional and every source is free to ignore a filter
    it does not support. The response reports which filters were applied
    so the interface never implies a narrowing that did not happen.
    """

    model_config = ConfigDict(extra="forbid")

    language: Optional[str] = Field(default=None, max_length=10)
    document_type: Optional[SourceType] = None
    court: Optional[str] = Field(default=None, max_length=120)
    court_code: Optional[str] = Field(default=None, max_length=40)
    year: Optional[int] = Field(default=None, ge=1836, le=2100)
    year_from: Optional[int] = Field(default=None, ge=1836, le=2100)
    year_to: Optional[int] = Field(default=None, ge=1836, le=2100)
    date_from: Optional[str] = Field(default=None, max_length=20)
    date_to: Optional[str] = Field(default=None, max_length=20)
    title: Optional[str] = Field(default=None, max_length=300)
    case_name: Optional[str] = Field(default=None, max_length=300)
    citation: Optional[str] = Field(default=None, max_length=150)
    judge: Optional[str] = Field(default=None, max_length=200)
    legal_provision: Optional[str] = Field(default=None, max_length=200)
    parties: Optional[str] = Field(default=None, max_length=300)
    subject: Optional[str] = Field(default=None, max_length=150)
    sort_by: Optional[str] = Field(default="relevance", max_length=50)

    @field_validator("language")
    @classmethod
    def _language(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip().lower()
        return value or None


class SourceDocumentSummary(BaseModel):
    """One search result, described with its provenance."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    source_document_id: str
    provider_class: ProviderClass
    source_type: SourceType
    title: str
    court_or_authority: Optional[str] = None
    document_date: Optional[str] = None
    language: Optional[str] = None
    case_reference: Optional[str] = None
    provision_reference: Optional[str] = None
    source_url: Optional[str] = None
    attribution: str
    content_access: ContentAccess
    permits_import: bool = False
    legal_status: LegalStatus = LegalStatus.UNKNOWN
    legal_status_note: str = ""
    excerpt: Optional[str] = None
    warnings: list[str] = Field(default_factory=list)
    retrieved_at: Optional[datetime] = None
    upstream_authority: Optional[str] = None
    judge: Optional[str] = None
    parties: Optional[str] = None
    subject: Optional[str] = None
    provisions: list[str] = Field(default_factory=list)
    score: Optional[float] = None


class SourceDocumentDetail(SourceDocumentSummary):
    """A single document, described with the metadata a reader needs."""

    model_config = ConfigDict(extra="forbid")

    judges: list[str] = Field(default_factory=list)
    parties: list[str] = Field(default_factory=list)
    acts_and_sections: list[str] = Field(default_factory=list)
    enacted_date: Optional[str] = None
    published_date: Optional[str] = None
    notification_date: Optional[str] = None
    commencement_date: Optional[str] = None
    corpus_version: Optional[str] = None
    equivalents: dict[str, Any] = Field(default_factory=dict)
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class SourceDocumentContent(BaseModel):
    """The readable body of a document, when the source permits it."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    source_document_id: str
    content_access: ContentAccess
    text: Optional[str] = None
    paragraphs: list[str] = Field(default_factory=list)
    pdf_reference: Optional[str] = None
    pdf_available: bool = False
    page_count: Optional[int] = None
    extraction_method: Optional[str] = None
    ocr_confidence: Optional[float] = None
    warnings: list[str] = Field(default_factory=list)
    retrieved_at: Optional[datetime] = None
    restriction_reason: Optional[str] = None


class SearchPage(BaseModel):
    """One page of results from one source."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    provider_class: ProviderClass
    query: str
    page: int = 1
    page_size: int = 10
    total_results: Optional[int] = None
    has_more: bool = False
    applied_filters: list[str] = Field(default_factory=list)
    unsupported_filters: list[str] = Field(default_factory=list)
    requested_filters: list[str] = Field(default_factory=list)
    results: list[SourceDocumentSummary] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    retrieved_at: Optional[datetime] = None


class SourceSearchResponse(BaseModel):
    """The combined result of a search across the enabled sources."""

    model_config = ConfigDict(extra="forbid")

    query: str
    page: int = 1
    page_size: int = 10
    results: list[SourceDocumentSummary] = Field(default_factory=list)
    sources_searched: list[str] = Field(default_factory=list)
    sources_skipped: dict[str, str] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    retrieved_at: Optional[datetime] = None


class ImportStep(BaseModel):
    """One step of an import, with the moment it was reached."""

    model_config = ConfigDict(extra="forbid")

    state: ImportState
    reached: bool = False
    at: Optional[datetime] = None
    note: str = ""


class ImportStatus(BaseModel):
    """The state of one import of a source document."""

    model_config = ConfigDict(extra="forbid")

    import_id: str
    source_id: str
    source_document_id: str
    source_document_title: str = ""
    state: ImportState
    steps: list[ImportStep] = Field(default_factory=list)
    case_id: Optional[str] = None
    document_id: Optional[str] = None
    checksum: Optional[str] = None
    provenance: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    error: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class SourceSearchRequest(BaseModel):
    """A validated request to search the legal sources."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=500)
    source_ids: list[str] = Field(default_factory=list, max_length=20)
    page: int = Field(default=1, ge=1, le=200)
    page_size: int = Field(default=10, ge=1, le=50)
    language: Optional[str] = Field(default=None, max_length=10)
    document_type: Optional[SourceType] = None
    court: Optional[str] = Field(default=None, max_length=120)
    year: Optional[int] = Field(default=None, ge=1836, le=2100)
    year_from: Optional[int] = Field(default=None, ge=1836, le=2100)
    year_to: Optional[int] = Field(default=None, ge=1836, le=2100)
    date_from: Optional[str] = Field(default=None, max_length=20)
    date_to: Optional[str] = Field(default=None, max_length=20)
    case_name: Optional[str] = Field(default=None, max_length=300)
    citation: Optional[str] = Field(default=None, max_length=150)
    judge: Optional[str] = Field(default=None, max_length=200)
    legal_provision: Optional[str] = Field(default=None, max_length=200)
    parties: Optional[str] = Field(default=None, max_length=300)
    subject: Optional[str] = Field(default=None, max_length=150)
    sort_by: Optional[str] = Field(default="relevance", max_length=50)
    generate_answer: bool = Field(default=False)

    @field_validator("query")
    @classmethod
    def _query(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Search query must not be empty.")
        return value

    @field_validator("source_ids")
    @classmethod
    def _source_ids(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            item = item.strip()
            if item and item not in cleaned:
                cleaned.append(item)
        return cleaned


class ImportDocumentRequest(BaseModel):
    """A validated request to import one source document into a case."""

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1, max_length=64)
    source_id: str = Field(min_length=1, max_length=64)
    source_document_id: str = Field(min_length=1, max_length=500)
    title: Optional[str] = Field(default=None, max_length=300)
    case_name: Optional[str] = Field(default=None, max_length=300)
    citation: Optional[str] = Field(default=None, max_length=150)
    judge: Optional[str] = Field(default=None, max_length=200)
    legal_provision: Optional[str] = Field(default=None, max_length=200)
    parties: Optional[str] = Field(default=None, max_length=300)
    subject: Optional[str] = Field(default=None, max_length=150)
    sort_by: Optional[str] = Field(default="relevance", max_length=50)
    document_type: Optional[str] = Field(default=None, max_length=50)
    note: Optional[str] = Field(default=None, max_length=500)


class SourceSettingsUpdate(BaseModel):
    """An administrative change to a source's availability."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool


DocumentKind = Literal[
    "statutory_text",
    "gazette_notification",
    "judicial_reasoning",
    "procedural_case_metadata",
    "secondary_commentary",
    "ai_summary",
]


__all__ = [
    "ContentAccess",
    "DiscoveryMethod",
    "DocumentKind",
    "HealthStatus",
    "ImportDocumentRequest",
    "ImportState",
    "ImportStatus",
    "ImportStep",
    "LegalStatus",
    "ProviderClass",
    "SearchFilters",
    "SearchPage",
    "SourceDescriptor",
    "SourceDocumentContent",
    "SourceDocumentDetail",
    "SourceDocumentSummary",
    "SourceHealth",
    "SourceSearchRequest",
    "SourceSearchResponse",
    "SourceSettingsUpdate",
    "SourceType",
]
