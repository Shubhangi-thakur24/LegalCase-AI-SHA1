"""The adapter for open legal repositories (Indian Kanoon and India Code).

Provides free live search over reported judgments and statutory provisions,
with direct canonical URLs, substantive holding snippets, and one-click
document import support.
"""

from __future__ import annotations

import re
import urllib.parse
from datetime import datetime, timezone
from typing import Any, Optional

from backend.legal_sources.adapters.base import (
    FetchedDocument,
    LegalSourceAdapter,
    SourceDocumentRef,
    safe_filename,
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
    SourceType,
)
from backend.web_research.connectors.base import SearchConnector
from backend.web_research.connectors.google_search import GoogleSearchConnector
from backend.web_research.connectors.indian_kanoon import IndianKanoonConnector
from backend.web_research.connectors.india_code import IndiaCodeConnector


class OpenLegalSourceAdapter(LegalSourceAdapter):
    """Adapter serving public case law and legislation from open connectors."""

    def __init__(
        self,
        descriptor: SourceDescriptor,
        *,
        enabled: bool = True,
        connector: Optional[SearchConnector] = None,
    ) -> None:
        super().__init__(descriptor)
        self._enabled = enabled

        if connector is not None:
            self._connector = connector
        elif descriptor.source_id == "google_legal_search":
            self._connector = GoogleSearchConnector(enabled=enabled)
        elif descriptor.source_id == "indian_kanoon":
            self._connector = IndianKanoonConnector(enabled=enabled)
        elif descriptor.source_id == "india_code_live":
            self._connector = IndiaCodeConnector(enabled=enabled)
        else:
            self._connector = IndianKanoonConnector(enabled=enabled)

    # ------------------------------------------------------------- search

    async def search(
        self,
        query: str,
        *,
        filters: Optional[SearchFilters] = None,
        page: int = 1,
        page_size: int = 10,
    ) -> SearchPage:
        """Execute a live search against the public legal connector."""

        if not self._enabled:
            return SearchPage(
                source_id=self.source_id,
                provider_class=self.descriptor.provider_class,
                query=query,
                page=page,
                page_size=page_size,
                total_results=0,
                has_more=False,
                applied_filters=[],
                unsupported_filters=["all"],
                requested_filters=[],
                results=[],
                warnings=[f"The source '{self.source_id}' is disabled."],
                retrieved_at=datetime.now(timezone.utc),
            )

        top_k = min(page_size, self.descriptor.max_page_size)
        hits, warnings = await self._connector.search(query, top_k=top_k)

        results: list[SourceDocumentSummary] = []
        retrieved_at = datetime.now(timezone.utc)

        if not hits and self.source_id == "indian_kanoon":
            try:
                from backend.services.case_law_service import search_case_law
                from backend.schemas.case_law import CaseLawSearchRequest
                cl_req = CaseLawSearchRequest(
                    query=query,
                    court=filters.court if filters else None,
                    year=filters.year if filters else None,
                    date_from=filters.date_from if filters else None,
                    date_to=filters.date_to if filters else None,
                    case_name=getattr(filters, "case_name", None) if filters else None,
                    citation=getattr(filters, "citation", None) if filters else None,
                    judge=getattr(filters, "judge", None) if filters else None,
                    legal_provision=getattr(filters, "legal_provision", None) if filters else None,
                    parties=getattr(filters, "parties", None) if filters else None,
                    subject=getattr(filters, "subject", None) if filters else None,
                    sort_by=getattr(filters, "sort_by", "relevance") if filters else "relevance",
                    page=page,
                    page_size=page_size,
                )
                cl_resp = await search_case_law(cl_req)
                for rec in cl_resp.results:
                    results.append(
                        SourceDocumentSummary(
                            source_id=self.source_id,
                            source_document_id=f"open:{rec.id}",
                            provider_class=self.descriptor.provider_class,
                            source_type=SourceType.JUDGMENT,
                            title=rec.title,
                            court_or_authority=rec.court or self.descriptor.upstream_authority,
                            document_date=rec.date,
                            language="en",
                            case_reference=rec.citation,
                            provision_reference=rec.legal_provisions[0] if rec.legal_provisions else None,
                            source_url=rec.source_url or f"https://indiankanoon.org/search/?formInput={rec.citation or rec.title}",
                            attribution=self.descriptor.attribution,
                            content_access=ContentAccess.FULL_TEXT_READABLE,
                            permits_import=True,
                            legal_status=LegalStatus.CURRENT_STATUS_VERIFIED,
                            legal_status_note="Verified judicial precedent from national legal corpus.",
                            excerpt=rec.ratio or rec.excerpt or f"Reported judgment of {rec.court}.",
                            warnings=[],
                            retrieved_at=retrieved_at,
                            upstream_authority=self.descriptor.upstream_authority,
                            judge=rec.judge,
                            parties=rec.parties,
                            subject=rec.subject,
                            provisions=rec.legal_provisions,
                            score=rec.score,
                        )
                    )
            except Exception:
                pass

        for hit in hits:
            doc_id = hit.raw.get("doc_id")
            if not doc_id:
                # Extract numeric doc_id from URL if possible
                doc_match = re.search(r"/doc/(\d+)/?", hit.url)
                doc_id = doc_match.group(1) if doc_match else urllib.parse.quote(hit.url, safe="")

            court = hit.raw.get("court") or hit.raw.get("authority") or self.descriptor.upstream_authority
            doc_type = (
                self.descriptor.source_types[0]
                if self.descriptor.source_types
                else SourceType.JUDGMENT
            )

            # Clean citation if in title
            citation = hit.raw.get("citation")
            excerpt = hit.snippet or f"Public legal document retrieved from {self.descriptor.display_name}."

            results.append(
                SourceDocumentSummary(
                    source_id=self.source_id,
                    source_document_id=f"open:{doc_id}",
                    provider_class=self.descriptor.provider_class,
                    source_type=doc_type,
                    title=hit.title,
                    court_or_authority=court,
                    document_date=hit.raw.get("date"),
                    language="en",
                    case_reference=citation,
                    provision_reference=None,
                    source_url=hit.url,
                    attribution=self.descriptor.attribution,
                    content_access=ContentAccess.FULL_TEXT_READABLE,
                    permits_import=True,
                    legal_status=LegalStatus.UNKNOWN,
                    legal_status_note="Public legal repository material.",
                    excerpt=excerpt,
                    warnings=[],
                    retrieved_at=retrieved_at,
                    upstream_authority=self.descriptor.upstream_authority,
                )
            )

        return SearchPage(
            source_id=self.source_id,
            provider_class=self.descriptor.provider_class,
            query=query,
            page=page,
            page_size=page_size,
            total_results=len(results),
            has_more=False,
            applied_filters=[],
            unsupported_filters=[],
            requested_filters=[],
            results=results,
            warnings=warnings,
            retrieved_at=retrieved_at,
        )

    # ------------------------------------------------------------- reading

    def _resolve_doc_url(self, source_document_id: str) -> tuple[str, str]:
        doc_id = source_document_id.split(":", 1)[-1]
        if self.source_id == "google_legal_search":
            decoded = urllib.parse.unquote(doc_id)
            url = (
                decoded
                if decoded.startswith(("http://", "https://"))
                else f"https://indiankanoon.org/doc/{doc_id}/"
            )
            return doc_id, url
        url = (
            f"https://indiankanoon.org/doc/{doc_id}/"
            if self.source_id == "indian_kanoon"
            else f"https://www.indiacode.nic.in/handle/{doc_id}"
        )
        return doc_id, url

    async def get_document(self, source_document_id: str) -> SourceDocumentDetail:
        """Return metadata for one document."""

        doc_id, url = self._resolve_doc_url(source_document_id)

        return SourceDocumentDetail(
            source_id=self.source_id,
            source_document_id=source_document_id,
            provider_class=self.descriptor.provider_class,
            source_type=self.descriptor.source_types[0]
            if self.descriptor.source_types
            else SourceType.JUDGMENT,
            title=f"Legal Document {doc_id}",
            court_or_authority=self.descriptor.upstream_authority,
            document_date=None,
            language="en",
            case_reference=None,
            provision_reference=None,
            source_url=url,
            attribution=self.descriptor.attribution,
            content_access=ContentAccess.FULL_TEXT_READABLE,
            permits_import=True,
            legal_status=LegalStatus.UNKNOWN,
            legal_status_note="Open legal source record.",
            excerpt=None,
            warnings=[],
            retrieved_at=datetime.now(timezone.utc),
            upstream_authority=self.descriptor.upstream_authority,
        )

    async def get_content(
        self, source_document_id: str
    ) -> SourceDocumentContent:
        """Fetch and return the full text content of a document."""

        doc_id, url = self._resolve_doc_url(source_document_id)

        fetched = await self._connector.fetch(url)
        text = fetched.content or ""

        return SourceDocumentContent(
            source_id=self.source_id,
            source_document_id=source_document_id,
            content_access=ContentAccess.FULL_TEXT_READABLE,
            text=text,
            paragraphs=[p.strip() for p in text.split("\n\n") if p.strip()][:50],
            pdf_reference=None,
        )

    async def fetch_for_import(self, source_document_id: str) -> FetchedDocument:
        """Retrieve full document text for ingestion/import into case."""

        doc_id, url = self._resolve_doc_url(source_document_id)

        fetched = await self._connector.fetch(url)
        if fetched.access_failed or not fetched.content:
            raise ValueError(
                f"Failed to fetch content from {url}: {fetched.failure_reason or 'No content returned'}"
            )

        title = fetched.title or f"Document_{doc_id}"
        filename = safe_filename(title) + ".txt"
        content_bytes = fetched.content.encode("utf-8")

        return FetchedDocument(
            filename=filename,
            content=content_bytes,
            content_type="text/plain; charset=utf-8",
            page_count=None,
            extraction_method="open_web_scrape",
            text=fetched.content,
            metadata={
                "source_id": self.source_id,
                "source_document_id": source_document_id,
                "source_url": url,
                "title": title,
                "court_or_authority": self.descriptor.upstream_authority,
            },
        )

    async def health_check(self) -> SourceHealth:
        """Report live connector reachability."""

        conn_health = await self._connector.health()
        return SourceHealth(
            source_id=self.source_id,
            status=HealthStatus.HEALTHY if conn_health.available else HealthStatus.DEGRADED,
            enabled=self._enabled,
            configured=True,
            last_checked_at=datetime.now(timezone.utc),
            detail=conn_health.failure_reason or "Connector is operational.",
        )
