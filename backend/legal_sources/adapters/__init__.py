"""The factory that hands out the adapter for a registered source.

Nothing outside this package builds an adapter. The registry decides
which sources exist, and the factory decides which adapter serves each
one, so a new source is added in one place.
"""

from __future__ import annotations

from typing import Optional

from backend.legal_sources.adapters.base import (
    FetchedDocument,
    LegalSourceAdapter,
    SourceDocumentRef,
    safe_filename,
)
from backend.legal_sources.adapters.ecourtsindia import ECourtsIndiaAdapter
from backend.legal_sources.adapters.india_code import IndiaCodeAdapter
from backend.legal_sources.adapters.official_link import OfficialLinkAdapter
from backend.legal_sources.adapters.open_india_law import OpenIndiaLawSourceAdapter
from backend.legal_sources.adapters.open_legal import OpenLegalSourceAdapter
from backend.legal_sources.registry import (
    ECOURTSINDIA_CASES,
    ECOURTSINDIA_INDIA_CODE,
    GOOGLE_LEGAL_SEARCH,
    INDIAN_KANOON,
    INDIA_CODE_LIVE,
    OPEN_INDIA_LAW,
    enabled_by_environment,
    get_source,
    list_sources,
)
from backend.legal_sources.schemas import ProviderClass, SourceDescriptor
from backend.legal_sources.adapters.open_india_law import OpenIndiaLawSourceAdapter
from backend.legal_sources.registry import OPEN_INDIA_LAW



def get_adapter(
    source_id: str,
    *,
    enabled: Optional[bool] = None,
) -> Optional[LegalSourceAdapter]:
    """Return the adapter for a source, or None when it is not registered.

    ``enabled`` is the effective state of the source, which the
    administrator may have set in the settings store. When it is not
    given, the environment decides.
    """

    descriptor = get_source(source_id)

    if descriptor is None:
        return None

    if enabled is None:
        enabled = enabled_by_environment(descriptor)

    if descriptor.source_id == OPEN_INDIA_LAW:
        return OpenIndiaLawSourceAdapter(descriptor, enabled=enabled)

    if descriptor.source_id in (INDIAN_KANOON, INDIA_CODE_LIVE, GOOGLE_LEGAL_SEARCH):
        return OpenLegalSourceAdapter(descriptor, enabled=enabled)

    if descriptor.source_id == ECOURTSINDIA_CASES:
        return ECourtsIndiaAdapter(enabled=enabled, descriptor=descriptor)

    if descriptor.source_id == ECOURTSINDIA_INDIA_CODE:
        return IndiaCodeAdapter(enabled=enabled, descriptor=descriptor)

    if descriptor.provider_class == ProviderClass.OFFICIAL_SOURCE:
        return OfficialLinkAdapter(descriptor, enabled=enabled)

    return None


def available_adapters(
    *,
    enabled: Optional[bool] = None,
) -> list[LegalSourceAdapter]:
    """Return an adapter for every registered source."""

    adapters: list[LegalSourceAdapter] = []

    for descriptor in list_sources():
        adapter = get_adapter(descriptor.source_id, enabled=enabled)

        if adapter is not None:
            adapters.append(adapter)

    return adapters


__all__ = [
    "ECourtsIndiaAdapter",
    "FetchedDocument",
    "IndiaCodeAdapter",
    "LegalSourceAdapter",
    "OfficialLinkAdapter",
    "OpenIndiaLawSourceAdapter",
    "SourceDocumentRef",
    "available_adapters",
    "get_adapter",
    "safe_filename",
]
