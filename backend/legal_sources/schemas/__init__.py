"""Legal source adapters and the schemas they share.

The schemas live in :mod:`backend.legal_sources.schemas.core` and are
re-exported here so that callers can import them in one step.
"""

from backend.legal_sources.schemas.core import (  # noqa: F401
    ContentAccess,
    DiscoveryMethod,
    DocumentKind,
    HealthStatus,
    ImportDocumentRequest,
    ImportState,
    ImportStatus,
    ImportStep,
    LegalStatus,
    ProviderClass,
    SearchFilters,
    SearchPage,
    SourceDescriptor,
    SourceDocumentContent,
    SourceDocumentDetail,
    SourceDocumentSummary,
    SourceHealth,
    SourceSearchRequest,
    SourceSearchResponse,
    SourceSettingsUpdate,
    SourceType,
)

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
