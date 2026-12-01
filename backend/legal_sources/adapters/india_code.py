"""The adapter for the India Code corpus of statutory text.

The corpus is the India Code published by the Ministry of Law and
Justice. It reaches the explorer through the eCourtsIndia Partner API
rather than through the ministry's own portal, because the portal
refuses automated clients at its edge and publishes no interface for
them. The text served here is therefore provider material: the
adapter labels it as such, and it links to the official portal so the
reader can see the authority's own copy.

One thing the adapter is careful about is legal status. The corpus
reports whether an instrument is in force. That is the provider's
reading of the corpus, not a dated notification from the government,
so the adapter never marks a status as verified. It reports the status
as pending verification, says what it was based on, and points at the
official source that would settle the question.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import re
from typing import Any, Optional

from backend.ecourts.client import ECourtsClient
from backend.ecourts.config import ECourtsProviderConfig, get_ecourts_config
from backend.legal_sources.adapters.base import (
    FetchedDocument,
    LegalSourceAdapter,
    SourceDocumentRef,
    safe_filename,
)
from backend.legal_sources.registry import ECOURTSINDIA_INDIA_CODE, get_source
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


def _config_for(enabled: bool) -> ECourtsProviderConfig:
    """Return the provider configuration the explorer should use."""

    base = get_ecourts_config()
    config = copy.copy(base)
    config.enabled = enabled
    return config


def _text(value: Any) -> Optional[str]:
    """Return a trimmed string, or None."""

    if not isinstance(value, str):
        return None

    trimmed = value.strip()

    return trimmed or None


def _summary_from_hit(
    hit: dict[str, Any],
    *,
    source: SourceDescriptor,
    retrieved_at: datetime,
) -> SourceDocumentSummary:
    """Map one corpus hit onto a source document summary."""

    act_key = _text(hit.get("key")) or ""
    number = _text(hit.get("number")) or ""
    title = _text(hit.get("title")) or "Statutory provision"
    heading = _text(hit.get("heading"))
    unit = _text(hit.get("unit")) or "s"

    reference = f"{title}, Section {number}"

    return SourceDocumentSummary(
        source_id=source.source_id,
        source_document_id=f"section:{act_key}:{number}",
        provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
        source_type="legislation",
        title=heading or reference,
        court_or_authority="India Code, Ministry of Law and Justice",
        document_date=None,
        language="en",
        case_reference=None,
        provision_reference=reference,
        source_url=_text(hit.get("url")),
        attribution=source.attribution,
        content_access=ContentAccess.FULL_TEXT_READABLE,
        permits_import=True,
        legal_status=LegalStatus.PENDING_VERIFICATION,
        legal_status_note=(
            "The corpus reports the instrument's status. That report has "
            "not been checked against a dated notification, so the status "
            "is not treated as verified. The official India Code portal is "
            "linked for that check."
        ),
        excerpt=None,
        warnings=[],
        retrieved_at=retrieved_at,
        upstream_authority=source.upstream_authority,
    )


class IndiaCodeAdapter(LegalSourceAdapter):
    """Read statutory text from the India Code corpus."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        descriptor: Optional[SourceDescriptor] = None,
    ) -> None:
        if descriptor is None:
            descriptor = get_source(ECOURTSINDIA_INDIA_CODE)

        if descriptor is None:
            raise ValueError(
                f"The source '{ECOURTSINDIA_INDIA_CODE}' is not registered."
            )

        super().__init__(descriptor)

        self._enabled = enabled
        self._config = _config_for(enabled)
        self._client = ECourtsClient(self._config)

    # ------------------------------------------------------------- search

    async def search(
        self,
        query: str,
        *,
        filters: Optional[SearchFilters] = None,
        page: int = 1,
        page_size: int = 10,
    ) -> SearchPage:
        """Return one page of statutory provisions."""

        filters = filters or SearchFilters()
        retrieved_at = datetime.now(timezone.utc)

        unsupported: list[str] = []

        if filters.court or filters.court_code:
            unsupported.append("court")

        if filters.language:
            unsupported.append("language")

        if filters.document_type is not None:
            unsupported.append("document type")

        if filters.year or filters.year_from or filters.year_to:
            unsupported.append("year")

        if filters.date_from or filters.date_to:
            unsupported.append("date")

        if filters.title:
            unsupported.append("title")

        # The corpus endpoint takes a result limit (1..10) rather than pages.
        effective_page_size = min(max(1, page_size), 10)
        limit = min(max(1, page * effective_page_size), 10)

        payload = await self._client.search_legislation_raw(
            query, limit=limit
        )

        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        hits = [item for item in data.get("hits", []) if isinstance(item, dict)]

        total = data.get("total")
        total_results = total if isinstance(total, int) else None

        start = (page - 1) * page_size
        window = hits[start : start + page_size]

        summaries = [
            _summary_from_hit(
                hit, source=self.descriptor, retrieved_at=retrieved_at
            )
            for hit in window
        ]

        has_more = bool(
            total_results is not None and start + page_size < total_results
        ) or (total_results is None and len(hits) == limit and limit < 50 and start + page_size < 50)

        warnings: list[str] = []

        if not self._config.is_configured:
            warnings.append(
                "The provider API key is not configured, so no statutory "
                "text was retrieved."
            )

        return SearchPage(
            source_id=self.source_id,
            provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
            query=query,
            page=page,
            page_size=page_size,
            total_results=total_results,
            has_more=has_more,
            applied_filters=[],
            unsupported_filters=unsupported,
            requested_filters=[],
            results=summaries,
            warnings=warnings,
            retrieved_at=retrieved_at,
        )

    # ------------------------------------------------------------ reading

    async def get_document(
        self,
        source_document_id: str,
    ) -> SourceDocumentDetail:
        """Return the metadata of one statutory provision."""

        ref = SourceDocumentRef.parse(source_document_id)
        retrieved_at = datetime.now(timezone.utc)

        if ref.kind == "act":
            payload = await self._client.resolve_act(ref.parts[0])
            data = (
                payload.get("data")
                if isinstance(payload.get("data"), dict)
                else {}
            )
            match = data.get("match") if isinstance(data.get("match"), dict) else {}

            title = _text(match.get("title")) or ref.parts[0]
            year = match.get("year")

            return SourceDocumentDetail(
                source_id=self.source_id,
                source_document_id=ref.to_identifier(),
                provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
                source_type="legislation",
                title=title,
                court_or_authority="India Code, Ministry of Law and Justice",
                document_date=str(year) if year else None,
                language="en",
                case_reference=None,
                provision_reference=title,
                source_url=_text(match.get("url")),
                attribution=self.descriptor.attribution,
                content_access=ContentAccess.METADATA_ONLY,
                permits_import=True,
                legal_status=LegalStatus.PENDING_VERIFICATION,
                legal_status_note=(
                    "The corpus reports the instrument's status, which has "
                    "not been checked against a dated notification."
                ),
                excerpt=None,
                warnings=[],
                retrieved_at=retrieved_at,
                upstream_authority=self.descriptor.upstream_authority,
                judges=[],
                parties=[],
                acts_and_sections=[],
                enacted_date=str(year) if year else None,
                published_date=None,
                notification_date=None,
                commencement_date=None,
                corpus_version=None,
                equivalents={
                    "act_key": _text(match.get("key")),
                    "candidates": data.get("candidates", []),
                },
                raw_metadata={"resolve": match},
            )

        if ref.kind != "section":
            raise ValueError(
                f"The source '{self.source_id}' does not hold {ref.kind} documents."
            )

        payload = await self._client.get_act_section(ref.parts[0], ref.parts[1])
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}

        act = data.get("act") if isinstance(data.get("act"), dict) else {}
        section = (
            data.get("section") if isinstance(data.get("section"), dict) else {}
        )

        title = _text(act.get("title")) or "Statutory instrument"
        number = _text(section.get("number")) or ref.parts[1]
        heading = _text(section.get("heading"))
        year = act.get("year")

        in_force = act.get("in_force")

        status = LegalStatus.PENDING_VERIFICATION
        status_note = (
            "The corpus reports the instrument's status. That report has "
            "not been checked against a dated notification, so the status "
            "is not treated as verified. The official India Code portal is "
            "linked for that check."
        )

        if in_force is False:
            status = LegalStatus.PENDING_VERIFICATION
            status_note = (
                "The corpus reports that this instrument is not in force. "
                "The date of repeal has not been checked against a dated "
                "notification, so the status is not treated as verified."
            )

        warnings: list[str] = []

        if section.get("children"):
            warnings.append(
                "This provision has sub-provisions. The text returned "
                "covers the provision itself; the sub-provisions are "
                "listed in the source document."
            )

        return SourceDocumentDetail(
            source_id=self.source_id,
            source_document_id=ref.to_identifier(),
            provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
            source_type="legislation",
            title=heading or f"{title}, Section {number}",
            court_or_authority="India Code, Ministry of Law and Justice",
            document_date=str(year) if year else None,
            language="en",
            case_reference=None,
            provision_reference=f"{title}, Section {number}",
            source_url=_text(section.get("url")) or _text(act.get("url")),
            attribution=self.descriptor.attribution,
            content_access=ContentAccess.FULL_TEXT_READABLE,
            permits_import=True,
            legal_status=status,
            legal_status_note=status_note,
            excerpt=None,
            warnings=warnings,
            retrieved_at=retrieved_at,
            upstream_authority=self.descriptor.upstream_authority,
            judges=[],
            parties=[],
            acts_and_sections=[f"{title}, Section {number}"],
            enacted_date=str(year) if year else None,
            published_date=None,
            notification_date=None,
            commencement_date=None,
            corpus_version=None,
            equivalents={
                "act_key": _text(act.get("key")),
                "unit": _text(section.get("unit")),
                "number": number,
            },
            raw_metadata={
                "act": act,
                "section": {
                    key: value
                    for key, value in section.items()
                    if key not in {"text", "footnotes_html", "children"}
                },
            },
        )

    async def get_content(
        self,
        source_document_id: str,
    ) -> SourceDocumentContent:
        """Return the readable text of one statutory provision."""

        ref = SourceDocumentRef.parse(source_document_id)

        if ref.kind == "act":
            return self._restricted_content(
                ref.to_identifier(),
                "An act is a collection of provisions. Open a section to "
                "read its text.",
            )

        if ref.kind != "section":
            raise ValueError(
                f"The source '{self.source_id}' does not hold {ref.kind} documents."
            )

        payload = await self._client.get_act_section(ref.parts[0], ref.parts[1])
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        section = (
            data.get("section") if isinstance(data.get("section"), dict) else {}
        )

        text = _text(section.get("text"))
        footnotes_raw = _text(section.get("footnotes_html"))
        footnotes = re.sub(r"<[^>]+>", " ", footnotes_raw).strip() if footnotes_raw else None

        warnings: list[str] = []

        if text is None:
            return SourceDocumentContent(
                source_id=self.source_id,
                source_document_id=ref.to_identifier(),
                content_access=ContentAccess.METADATA_ONLY,
                text=None,
                paragraphs=[],
                pdf_available=False,
                extraction_method="provider_text",
                warnings=[
                    "The corpus returned this provision without text."
                ],
                retrieved_at=datetime.now(timezone.utc),
            )

        body = text

        if footnotes:
            body = f"{text}\n\n{footnotes}"

        paragraphs = [
            block.strip() for block in body.split("\n") if block.strip()
        ]

        return SourceDocumentContent(
            source_id=self.source_id,
            source_document_id=ref.to_identifier(),
            content_access=ContentAccess.FULL_TEXT_READABLE,
            text=body,
            paragraphs=paragraphs,
            pdf_reference=None,
            pdf_available=False,
            extraction_method="provider_text",
            warnings=warnings,
            retrieved_at=datetime.now(timezone.utc),
        )

    # ------------------------------------------------------------- import

    async def fetch_for_import(
        self,
        source_document_id: str,
    ) -> FetchedDocument:
        """Return the text of one provision for the import step."""

        if not self.permits_import:
            raise PermissionError(
                f"The source '{self.source_id}' does not allow its material "
                "to be stored locally."
            )

        ref = SourceDocumentRef.parse(source_document_id)

        if ref.kind != "section":
            raise ValueError(
                f"The source '{self.source_id}' can only import a section."
            )

        content = await self.get_content(ref.to_identifier())

        if not content.text:
            raise LookupError(
                "The corpus returned no text for this provision, so there "
                "is nothing to import."
            )

        title = ref.parts[1]

        return FetchedDocument(
            filename=safe_filename(
                f"section-{title}.txt", fallback="statutory-text.txt"
            ),
            content=content.text.encode("utf-8"),
            content_type="text/plain; charset=utf-8",
            text=content.text,
            extraction_method="provider_text",
            metadata={
                "source_id": self.source_id,
                "source_document_id": ref.to_identifier(),
                "act_key": ref.parts[0],
                "section_number": ref.parts[1],
                "document_kind": "statutory_text",
            },
        )

    # ------------------------------------------------------------- health

    async def health_check(self) -> SourceHealth:
        """Return the current condition of the source."""

        if not self._config.is_configured:
            return self._not_configured_health(
                "The eCourtsIndia API key is not configured."
            )

        if not self._enabled:
            return SourceHealth(
                source_id=self.source_id,
                status=HealthStatus.DISABLED,
                enabled=False,
                configured=True,
                detail="The source is turned off.",
            )

        started = datetime.now(timezone.utc)

        try:
            payload = await self._client.acts_status()
        except Exception as exc:  # noqa: BLE001 - the reason is reported
            return SourceHealth(
                source_id=self.source_id,
                status=HealthStatus.UNAVAILABLE,
                enabled=True,
                configured=True,
                last_checked_at=started,
                error=str(exc),
                detail="The corpus status endpoint did not answer.",
            )

        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}

        return SourceHealth(
            source_id=self.source_id,
            status=HealthStatus.HEALTHY,
            enabled=True,
            configured=True,
            last_successful_verification=datetime.now(timezone.utc),
            last_checked_at=started,
            detail=(
                "The corpus answered its status endpoint "
                f"(version {data.get('version')}, "
                f"{data.get('provisions')} provisions)."
            ),
        )


__all__ = ["IndiaCodeAdapter"]
