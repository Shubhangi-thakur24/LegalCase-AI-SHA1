"""The API shapes of the legal content explorer.

The explorer is a reader, not a second document store. Everything it
returns is a description of material that lives somewhere else, and
every description carries the name of the authority that published it
and the service that served it.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from backend.legal_sources.schemas import (
    ContentAccess,
    HealthStatus,
    ImportDocumentRequest,
    ImportState,
    LegalStatus,
    ProviderClass,
    SourceDocumentContent,
    SourceDocumentDetail,
    SourceDocumentSummary,
    SourceHealth,
    SourceType,
)


class LegalSourceResponse(BaseModel):
    """One registered source, with its present condition."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    display_name: str
    provider_class: ProviderClass
    upstream_authority: Optional[str] = None
    base_url: str
    source_types: list[SourceType] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    discovery_methods: list[str] = Field(default_factory=list)
    content_access: ContentAccess
    permits_full_text_reading: bool
    permits_import: bool
    permits_redistribution: bool
    verified_endpoints: list[str] = Field(default_factory=list)
    official_search_url: Optional[str] = None
    max_page_size: int
    attribution: str
    notes: str
    enabled: bool
    health: Optional[SourceHealth] = None


class LegalSourceListResponse(BaseModel):
    """Every registered source."""

    model_config = ConfigDict(extra="forbid")

    sources: list[LegalSourceResponse] = Field(default_factory=list)
    enabled_source_ids: list[str] = Field(default_factory=list)
    generated_at: Optional[str] = None


class LegalSourceSearchResponse(BaseModel):
    """The result of a search across the enabled sources."""

    model_config = ConfigDict(extra="forbid")

    query: str
    page: int
    page_size: int
    results: list[SourceDocumentSummary] = Field(default_factory=list)
    sources_searched: list[str] = Field(default_factory=list)
    sources_skipped: dict[str, str] = Field(default_factory=dict)
    applied_filters: list[str] = Field(default_factory=list)
    unsupported_filters: list[str] = Field(default_factory=list)
    requested_filters: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    retrieved_at: Optional[str] = None
    answer: Optional[str] = None
    sections: Optional[dict[str, str]] = None


class LegalSourceDocumentResponse(BaseModel):
    """One document, described with its provenance."""

    model_config = ConfigDict(extra="forbid")

    document: SourceDocumentDetail
    provider_class: ProviderClass
    official_search_url: Optional[str] = None
    permits_import: bool
    import_state: str = ImportState.METADATA_AVAILABLE.value


class LegalSourceContentResponse(BaseModel):
    """The readable body of a document, when the source allows it."""

    model_config = ConfigDict(extra="forbid")

    content: SourceDocumentContent
    provider_class: ProviderClass
    attribution: str
    official_search_url: Optional[str] = None
    permits_import: bool


class LegalSourceImportResponse(BaseModel):
    """The state of one import."""

    model_config = ConfigDict(extra="forbid")

    import_id: str
    source_id: str
    source_document_id: str
    source_document_title: str = ""
    state: ImportState
    case_id: Optional[str] = None
    document_id: Optional[str] = None
    checksum: Optional[str] = None
    provenance: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    error: Optional[str] = None
    steps: list[dict[str, Any]] = Field(default_factory=list)


class LegalSourceImportListResponse(BaseModel):
    """The import ledger of one case."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    imports: list[LegalSourceImportResponse] = Field(default_factory=list)


class LegalSourceSettingsResponse(BaseModel):
    """The stored switch for one source."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    enabled: bool
    updated_at: Optional[str] = None


__all__ = [
    "ImportDocumentRequest",
    "LegalSourceContentResponse",
    "LegalSourceDocumentResponse",
    "LegalSourceImportListResponse",
    "LegalSourceImportResponse",
    "LegalSourceListResponse",
    "LegalSourceResponse",
    "LegalSourceSearchResponse",
    "LegalSourceSettingsResponse",
]
