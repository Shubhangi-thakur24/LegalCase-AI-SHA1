"""The adapter for official portals that are reached by link.

Some of the official portals are not readable by machine. The Supreme
Court's judgment search asks for a CAPTCHA, the Gazette requires a
registered account, and India Code's own service refuses automated
clients at its edge. The explorer does not work around any of that.

Instead these portals are registered with what they are: the authority
that publishes the material, the place to look for it, and the fact
that the explorer holds no copy of it. A reader who follows the link
reads the material at the source. A reader who wants the material in
the case library uploads it, and the upload is recorded as a local
upload rather than as something the portal gave us.

The adapter never makes a request to the portal. That is the point of
it.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import quote

from backend.legal_sources.adapters.base import (
    LegalSourceAdapter,
    SourceDocumentRef,
)
from backend.legal_sources.schemas import (
    ContentAccess,
    HealthStatus,
    LegalStatus,
    ProviderClass,
    SearchFilters,
    SearchPage,
    SourceDescriptor,
    SourceDocumentContent,
    SourceDocumentDetail,
    SourceDocumentSummary,
    SourceHealth,
)


class OfficialLinkAdapter(LegalSourceAdapter):
    """Point a reader at an official portal without retrieving from it."""

    def __init__(
        self,
        descriptor: SourceDescriptor,
        *,
        enabled: bool = True,
    ) -> None:
        super().__init__(descriptor)
        self._enabled = enabled

    # ------------------------------------------------------------- search

    async def search(
        self,
        query: str,
        *,
        filters: Optional[SearchFilters] = None,
        page: int = 1,
        page_size: int = 10,
    ) -> SearchPage:
        """Return the portal's own search link for the query.

        There is no result list. The portal does not offer one that may
        be read by machine, and the explorer does not pretend otherwise.
        """

        retrieved_at = datetime.now(timezone.utc)

        search_url = self._search_url(query)

        summary = SourceDocumentSummary(
            source_id=self.source_id,
            source_document_id=f"official:{quote(query, safe='')}",
            provider_class=ProviderClass.OFFICIAL_SOURCE,
            source_type=self.descriptor.source_types[0]
            if self.descriptor.source_types
            else "other",
            title=f"Search {self.descriptor.display_name}",
            court_or_authority=self.descriptor.upstream_authority,
            document_date=None,
            language=None,
            case_reference=None,
            provision_reference=None,
            source_url=search_url,
            attribution=self.descriptor.attribution,
            content_access=ContentAccess.RESTRICTED,
            permits_import=False,
            legal_status=LegalStatus.UNKNOWN,
            legal_status_note=(
                "Nothing has been retrieved from this portal, so no status "
                "has been assessed."
            ),
            excerpt=(
                "This source is linked, not read. The search below opens "
                "at the portal itself."
            ),
            warnings=[
                "This source is reached by link. The explorer holds no "
                "copy of the material and cannot import it."
            ],
            retrieved_at=retrieved_at,
            upstream_authority=self.descriptor.upstream_authority,
        )

        return SearchPage(
            source_id=self.source_id,
            provider_class=ProviderClass.OFFICIAL_SOURCE,
            query=query,
            page=page,
            page_size=page_size,
            total_results=None,
            has_more=False,
            applied_filters=[],
            unsupported_filters=["all"],
            requested_filters=[],
            results=[summary],
            warnings=[
                "This source is reached by link. The explorer does not "
                "retrieve from it, so the results are the portal's own "
                "search and nothing more."
            ],
            retrieved_at=retrieved_at,
        )

    # ------------------------------------------------------------ reading

    async def get_document(
        self,
        source_document_id: str,
    ) -> SourceDocumentDetail:
        """Return the metadata of the linked portal page."""

        ref = SourceDocumentRef.parse(source_document_id)
        retrieved_at = datetime.now(timezone.utc)

        return SourceDocumentDetail(
            source_id=self.source_id,
            source_document_id=ref.to_identifier(),
            provider_class=ProviderClass.OFFICIAL_SOURCE,
            source_type=self.descriptor.source_types[0]
            if self.descriptor.source_types
            else "other",
            title=self.descriptor.display_name,
            court_or_authority=self.descriptor.upstream_authority,
            document_date=None,
            language=None,
            case_reference=None,
            provision_reference=None,
            source_url=self._search_url(ref.parts[0] if ref.parts else ""),
            attribution=self.descriptor.attribution,
            content_access=ContentAccess.RESTRICTED,
            permits_import=False,
            legal_status=LegalStatus.UNKNOWN,
            legal_status_note=(
                "Nothing has been retrieved from this portal, so no status "
                "has been assessed."
            ),
            excerpt=None,
            warnings=[
                "This source is reached by link. The explorer holds no "
                "copy of the material and cannot import it."
            ],
            retrieved_at=retrieved_at,
            upstream_authority=self.descriptor.upstream_authority,
            judges=[],
            parties=[],
            acts_and_sections=[],
            enacted_date=None,
            published_date=None,
            notification_date=None,
            commencement_date=None,
            corpus_version=None,
            equivalents={},
            raw_metadata={"notes": self.descriptor.notes},
        )

    async def get_content(
        self,
        source_document_id: str,
    ) -> SourceDocumentContent:
        """Report that this source cannot be read by the explorer."""

        return self._restricted_content(
            source_document_id,
            "This source is reached by link. The material has to be read "
            "at the portal, and any copy the user wants in the case "
            "library has to be uploaded as a local document.",
        )

    # ------------------------------------------------------------- import

    async def fetch_for_import(self, source_document_id: str) -> Any:
        """Refuse to import from a source that is only linked."""

        raise PermissionError(
            f"The source '{self.source_id}' is reached by link, so the "
            "explorer holds no copy of it and cannot import it. Upload "
            "the document to the case instead."
        )

    # ------------------------------------------------------------- health

    async def health_check(self) -> SourceHealth:
        """Return the condition of the source.

        No request is made. The source is a link, and a link is either
        configured or it is not.
        """

        if not self._enabled:
            return SourceHealth(
                source_id=self.source_id,
                status=HealthStatus.DISABLED,
                enabled=False,
                configured=True,
                detail="The source is turned off.",
            )

        return SourceHealth(
            source_id=self.source_id,
            status=HealthStatus.HEALTHY,
            enabled=True,
            configured=True,
            last_successful_verification=datetime.now(timezone.utc),
            last_checked_at=datetime.now(timezone.utc),
            detail=(
                "The source is registered and linked. No request is made "
                "to the portal, so there is nothing to fall over."
            ),
        )

    # ------------------------------------------------------------ helpers

    def _search_url(self, query: str) -> str:
        """Return the portal link that carries the query."""

        base = self.descriptor.base_url
        template = self.descriptor.official_search_url_template

        if not template:
            return base

        if "{query}" in template:
            return template.replace("{query}", quote(query, safe=""))

        return template


__all__ = ["OfficialLinkAdapter"]
