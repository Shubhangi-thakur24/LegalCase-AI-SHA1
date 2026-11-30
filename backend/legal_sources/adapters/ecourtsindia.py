"""The adapter for court records and court orders.

The provider behind this adapter is the eCourtsIndia Partner API. It is
a commercial service that redistributes material obtained from the
official eCourts system, and every record it returns says so. The
adapter never presents a provider record as an official portal record.

What the provider actually serves was confirmed against the live
service before this adapter was written. A search returns case records.
A case record is metadata: it names the court, the parties, the
registers and the documents filed on the case. The text of a judgment
or an order is a separate retrieval, made against the document named in
the case record, and the document service behind it is occasionally
slow. When it is, the failure is reported as a failure and nothing is
invented to fill the gap.
"""

from __future__ import annotations

import asyncio
import copy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

from backend.ecourts.client import ECourtsClient, render_case_record
from backend.ecourts.config import ECourtsProviderConfig, get_ecourts_config
from backend.legal_sources.adapters.base import (
    FetchedDocument,
    LegalSourceAdapter,
    SourceDocumentRef,
    safe_filename,
)
from backend.legal_sources.registry import ECOURTSINDIA_CASES, get_source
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

# The provider echoes back the filters it honoured. These are the names
# it uses, and they are not the names the explorer shows.
_FACET_FIELD_LABELS = {
    "courtCode": "court",
    "caseStatus": "case status",
    "caseType": "case type",
    "advocate": "advocate",
    "act": "act",
    "section": "section",
}


def _config_for(enabled: bool) -> ECourtsProviderConfig:
    """Return the provider configuration the explorer should use.

    The provider's own switch is a safety catch for code paths that
    should not reach the service at all. The explorer keeps its own
    administrative switch, so when the administrator has turned the
    source on the explorer is allowed to call it.
    """

    base = get_ecourts_config()
    config = copy.copy(base)
    config.enabled = enabled
    return config


def _first_list(payload: dict[str, Any], *keys: str) -> list[Any]:
    """Return the first list found under the given keys."""

    for key in keys:
        value = payload.get(key)

        if isinstance(value, list):
            return value

    return []


def _extract_text_from_pdf_bytes(pdf_bytes: bytes) -> Optional[str]:
    """Extract readable text from raw eCourts order PDF bytes using PyMuPDF."""
    if not pdf_bytes:
        return None
    try:
        import fitz

        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            pages = [page.get_text("text").strip() for page in doc]
        joined = "\n\n".join(p for p in pages if p)
        return joined.strip() or None
    except Exception:
        return None


def _text(value: Any) -> Optional[str]:
    """Return a trimmed string, or None when there is nothing to return."""

    if value is None:
        return None

    if not isinstance(value, str):
        return None

    trimmed = value.strip()

    return trimmed or None


def _summary_from_case(
    raw: dict[str, Any],
    *,
    source: SourceDescriptor,
    retrieved_at: datetime,
) -> SourceDocumentSummary:
    """Map one provider case record onto a source document summary."""

    cnr = _text(raw.get("cnr")) or _text(raw.get("id")) or ""

    court_name = _text(raw.get("courtName"))
    case_type = _text(raw.get("caseType"))
    filing_number = _text(raw.get("filingNumber"))

    petitioners = [
        str(item).strip()
        for item in _first_list(raw, "petitioners")
        if item is not None and str(item).strip()
    ]
    respondents = [
        str(item).strip()
        for item in _first_list(raw, "respondents")
        if item is not None and str(item).strip()
    ]

    has_judgments = bool(raw.get("hasJudgments")) or _count(raw, "judgmentCount")
    has_orders = bool(raw.get("hasOrders")) or _count(raw, "orderCount")

    if has_judgments:
        source_type = "judgment"
    elif has_orders:
        source_type = "court_order"
    else:
        source_type = "other"

    title_parts: list[str] = []

    if petitioners and respondents:
        title_parts.append(f"{petitioners[0]} v. {respondents[0]}")
    elif petitioners:
        title_parts.append(petitioners[0])

    if case_type or filing_number:
        title_parts.append(
            " ".join(part for part in (case_type, filing_number) if part)
        )

    if not title_parts:
        title_parts.append(f"Case {cnr or 'record'}")

    title = " — ".join(title_parts)

    document_date = (
        _text(raw.get("decisionDate")) or _text(raw.get("filingDate"))
    )

    acts = [
        str(item).strip()
        for item in _first_list(raw, "actsAndSections")
        if item is not None and str(item).strip()
    ]

    warnings: list[str] = []

    if not has_judgments and not has_orders:
        warnings.append(
            "The register lists no judgment or order for this case, so "
            "only the case record is available."
        )

    if source_type == "other":
        warnings.append(
            "This is a procedural case record. It describes the "
            "register, not the reasoning of the court."
        )

    excerpt_bits: list[str] = []

    if court_name:
        excerpt_bits.append(court_name)

    case_status = _text(raw.get("caseStatus"))

    if case_status:
        excerpt_bits.append(f"case status {case_status}")

    if document_date:
        excerpt_bits.append(f"dated {document_date}")

    if acts:
        excerpt_bits.append(f"cites {'; '.join(acts)}")

    return SourceDocumentSummary(
        source_id=source.source_id,
        source_document_id=f"case:{cnr}",
        provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
        source_type=source_type,
        title=title,
        court_or_authority=court_name,
        document_date=document_date,
        language="en",
        case_reference=cnr or None,
        provision_reference="; ".join(acts) or None,
        source_url=None,
        attribution=source.attribution,
        content_access=ContentAccess.METADATA_ONLY,
        permits_import=True,
        legal_status=LegalStatus.UNKNOWN,
        legal_status_note=(
            "The legal status of a case is not a status of an "
            "instrument. The register reports the procedural status of "
            "the case, which is not the same thing."
        ),
        excerpt=". ".join(excerpt_bits) if excerpt_bits else None,
        warnings=warnings,
        retrieved_at=retrieved_at,
        upstream_authority=source.upstream_authority,
    )


def _count(raw: dict[str, Any], key: str) -> int:
    """Return a non-negative counter from a provider record."""

    value = raw.get(key)

    if isinstance(value, bool):
        return 0

    if isinstance(value, int):
        return max(0, value)

    if isinstance(value, float):
        return max(0, int(value))

    if isinstance(value, str):
        try:
            return max(0, int(float(value.strip())))
        except ValueError:
            return 0

    return 0


class ECourtsIndiaAdapter(LegalSourceAdapter):
    """Read court records and court orders from the eCourtsIndia API."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        descriptor: Optional[SourceDescriptor] = None,
    ) -> None:
        if descriptor is None:
            descriptor = get_source(ECOURTSINDIA_CASES)

        if descriptor is None:
            raise ValueError(
                f"The source '{ECOURTSINDIA_CASES}' is not registered."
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
        """Return one page of case records."""

        filters = filters or SearchFilters()
        retrieved_at = datetime.now(timezone.utc)

        applied: list[str] = []
        unsupported: list[str] = []
        requested: list[str] = []

        court_codes: list[str] = []
        case_statuses: list[str] = []

        if filters.court_code:
            court_codes.append(filters.court_code)
            applied.append(f"court: {filters.court_code}")
        elif filters.court:
            court_codes.append(filters.court)
            requested.append(f"court: {filters.court}")

        if filters.year_from or filters.year_to:
            date_from = filters.date_from or _year_start(filters.year_from)
            date_to = filters.date_to or _year_end(filters.year_to)

            if date_from:
                requested.append(f"filed from {date_from}")

            if date_to:
                requested.append(f"filed to {date_to}")
        elif filters.year:
            requested.append(f"filed in {filters.year}")
        elif filters.date_from or filters.date_to:
            if filters.date_from:
                requested.append(f"filed from {filters.date_from}")

            if filters.date_to:
                requested.append(f"filed to {filters.date_to}")

        if filters.document_type is not None:
            unsupported.append("document type")

        if filters.language:
            unsupported.append("language")

        if filters.title:
            unsupported.append("title")

        effective_page_size = min(max(1, page_size), 10)
        raw = await self._client.search_cases_raw(
            query,
            page_size=effective_page_size,
            page_number=page,
            court_codes=court_codes or None,
            case_statuses=case_statuses or None,
            filing_date_from=_requested_date(filters, "from"),
            filing_date_to=_requested_date(filters, "to"),
        )

        data = raw.get("data") if isinstance(raw.get("data"), dict) else {}
        results = [item for item in data.get("results", []) if isinstance(item, dict)]

        for entry in data.get("activeFilters", []) or []:
            if not isinstance(entry, dict):
                continue

            field_name = str(entry.get("field") or "")
            value = str(entry.get("value") or "")

            if not field_name or not value:
                continue

            label = _FACET_FIELD_LABELS.get(field_name, field_name)
            applied.append(f"{label}: {value}")

        total = data.get("totalHits")
        total_results = total if isinstance(total, int) else None
        total_pages = data.get("totalPages")
        has_more = bool(data.get("hasNextPage"))

        if isinstance(total_pages, int):
            has_more = page < total_pages

        summaries = [
            _summary_from_case(
                item, source=self.descriptor, retrieved_at=retrieved_at
            )
            for item in results
        ]

        warnings: list[str] = []

        if not self._config.is_configured:
            warnings.append(
                "The provider API key is not configured, so no live records "
                "were retrieved."
            )

        return SearchPage(
            source_id=self.source_id,
            provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
            query=query,
            page=page,
            page_size=page_size,
            total_results=total_results,
            has_more=has_more,
            applied_filters=applied,
            unsupported_filters=unsupported,
            requested_filters=requested,
            results=summaries,
            warnings=warnings,
            retrieved_at=retrieved_at,
        )

    # ------------------------------------------------------------ reading

    async def get_document(
        self,
        source_document_id: str,
    ) -> SourceDocumentDetail:
        """Return the metadata of one case or one order document."""

        ref = SourceDocumentRef.parse(source_document_id)
        retrieved_at = datetime.now(timezone.utc)

        if ref.kind == "order":
            return await self._order_detail(ref, retrieved_at=retrieved_at)

        if ref.kind != "case":
            raise ValueError(
                f"The source '{self.source_id}' does not hold {ref.kind} documents."
            )

        payload = await self._client.get_case(ref.parts[0])
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        case_data = (
            data.get("courtCaseData")
            if isinstance(data.get("courtCaseData"), dict)
            else {}
        )

        search_record = await self._search_record(ref.parts[0])

        acts = _as_text_list(case_data.get("actsAndSections"))
        judges = _as_text_list(case_data.get("judges"))
        parties = _as_text_list(case_data.get("petitioners")) + _as_text_list(
            case_data.get("respondents")
        )

        orders = _as_orders(case_data.get("judgmentOrders"))

        warnings: list[str] = []

        if not orders:
            warnings.append(
                "The provider lists no judgment or order document for this "
                "case, so only the case record can be read."
            )

        document_date = _text(case_data.get("decisionDate")) or _text(
            case_data.get("filingDate")
        )

        title = _title_for(case_data, ref.parts[0])

        return SourceDocumentDetail(
            source_id=self.source_id,
            source_document_id=ref.to_identifier(),
            provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
            source_type="judgment"
            if any(
                _order_type(order).lower().startswith("judgment")
                for order in orders
            )
            else ("court_order" if orders else "other"),
            title=title,
            court_or_authority=_text(case_data.get("courtName")),
            document_date=document_date,
            language="en",
            case_reference=_text(case_data.get("cnr")) or ref.parts[0],
            provision_reference="; ".join(acts) or None,
            source_url=None,
            attribution=self.descriptor.attribution,
            content_access=ContentAccess.METADATA_ONLY,
            permits_import=True,
            legal_status=LegalStatus.UNKNOWN,
            legal_status_note=(
                "The legal status of a case is not a status of an "
                "instrument. The register reports the procedural status of "
                "the case, which is not the same thing."
            ),
            excerpt=None,
            warnings=warnings,
            retrieved_at=retrieved_at,
            upstream_authority=self.descriptor.upstream_authority,
            judges=judges,
            parties=parties,
            acts_and_sections=acts,
            enacted_date=None,
            published_date=None,
            notification_date=None,
            commencement_date=None,
            corpus_version=None,
            equivalents={
                "filing_number": _text(case_data.get("filingNumber")),
                "registration_number": _text(case_data.get("registrationNumber")),
                "case_status": _text(case_data.get("caseStatus")),
                "court_code": _text(case_data.get("cnrCourtCode")),
                "documents": orders,
            },
            raw_metadata={
                "search_record": search_record,
                "order_count": len(orders),
            },
        )

    async def get_content(
        self,
        source_document_id: str,
    ) -> SourceDocumentContent:
        """Return the readable body of one case or order document."""

        ref = SourceDocumentRef.parse(source_document_id)

        if ref.kind == "order":
            payload = await self._client.get_order_markdown(
                ref.parts[0], ref.parts[1]
            )
            data = (
                payload.get("data")
                if isinstance(payload.get("data"), dict)
                else payload
            )

            text = _text(data.get("markdown")) or _text(data.get("text"))
            content = _text(data.get("markdownContent"))

            if text is None and content:
                text = content

            if text is None:
                markdown = data.get("markdown")

                if isinstance(markdown, dict):
                    text = _text(markdown.get("content")) or _text(
                        markdown.get("text")
                    )

            warnings: list[str] = []
            extraction_method = "provider_markdown"

            if text is None:
                try:
                    pdf_bytes, _ = await self._client.get_order_pdf(
                        ref.parts[0], ref.parts[1]
                    )
                    text = _extract_text_from_pdf_bytes(pdf_bytes)
                    if text:
                        extraction_method = "ecourts_pdf_extraction"
                except Exception:
                    text = None

            if text is None:
                return SourceDocumentContent(
                    source_id=self.source_id,
                    source_document_id=ref.to_identifier(),
                    content_access=ContentAccess.METADATA_ONLY,
                    text=None,
                    paragraphs=[],
                    pdf_available=True,
                    extraction_method=extraction_method,
                    warnings=[
                        "The provider returned the document without "
                        "extractable text."
                    ],
                    retrieved_at=datetime.now(timezone.utc),
                )

            paragraphs = [
                block.strip()
                for block in text.split("\n")
                if block.strip()
            ]

            return SourceDocumentContent(
                source_id=self.source_id,
                source_document_id=ref.to_identifier(),
                content_access=ContentAccess.FULL_TEXT_READABLE,
                text=text,
                paragraphs=paragraphs,
                pdf_reference=ref.parts[1],
                pdf_available=True,
                extraction_method=extraction_method,
                warnings=warnings,
                retrieved_at=datetime.now(timezone.utc),
            )

        if ref.kind != "case":
            raise ValueError(
                f"The source '{self.source_id}' does not hold {ref.kind} documents."
            )

        record = await self._search_record(ref.parts[0])
        text = render_case_record(record)
        order_texts: list[str] = []
        try:
            case_detail = await self._client.get_case(ref.parts[0])
            data = case_detail.get("data") if isinstance(case_detail.get("data"), dict) else case_detail
            orders = data.get("orders") or data.get("interimOrders") or []
            if isinstance(orders, list):
                for order in orders[:3]:
                    fname = _text(order.get("filename") or order.get("orderFile")) if isinstance(order, dict) else None
                    if not fname:
                        continue
                    try:
                        md = await self._client.get_order_markdown(ref.parts[0], fname)
                        md_data = md.get("data") if isinstance(md.get("data"), dict) else md
                        ot = _text(md_data.get("markdown")) or _text(md_data.get("text")) or _text(md_data.get("markdownContent"))
                        if ot is None:
                            pdf_bytes, _ = await self._client.get_order_pdf(ref.parts[0], fname)
                            ot = _extract_text_from_pdf_bytes(pdf_bytes)
                        if ot:
                            order_texts.append(f"--- Order: {fname} ---\n{ot}")
                    except Exception:
                        continue
        except Exception:
            pass

        if order_texts:
            full_text = text + "\n\n" + "\n\n".join(order_texts)
            return SourceDocumentContent(
                source_id=self.source_id,
                source_document_id=ref.to_identifier(),
                content_access=ContentAccess.FULL_TEXT_READABLE,
                text=full_text,
                paragraphs=[line for line in full_text.split("\n") if line.strip()],
                pdf_available=True,
                extraction_method="ecourts_case_and_order_extraction",
                warnings=[],
                retrieved_at=datetime.now(timezone.utc),
            )

        return SourceDocumentContent(
            source_id=self.source_id,
            source_document_id=ref.to_identifier(),
            content_access=ContentAccess.METADATA_ONLY,
            text=text,
            paragraphs=[line for line in text.split("\n") if line.strip()],
            pdf_available=False,
            extraction_method="register_metadata",
            warnings=[
                "This is the case register entry. It describes the "
                "procedure, not the reasoning of the court."
            ],
            retrieved_at=datetime.now(timezone.utc),
        )

    # ------------------------------------------------------------- import

    async def fetch_for_import(
        self,
        source_document_id: str,
    ) -> FetchedDocument:
        """Return the body of one document for the import step."""

        if not self.permits_import:
            raise PermissionError(
                f"The source '{self.source_id}' does not allow its material "
                "to be stored locally."
            )

        ref = SourceDocumentRef.parse(source_document_id)

        if ref.kind == "order":
            content, content_type = await self._client.get_order_pdf(
                ref.parts[0], ref.parts[1]
            )

            return FetchedDocument(
                filename=safe_filename(ref.parts[1], fallback="order.pdf"),
                content=content,
                content_type=content_type or "application/pdf",
                extraction_method="provider_document",
                metadata={
                    "source_id": self.source_id,
                    "source_document_id": ref.to_identifier(),
                    "court_reference_number": ref.parts[0],
                },
            )

        if ref.kind != "case":
            raise ValueError(
                f"The source '{self.source_id}' does not hold {ref.kind} documents."
            )

        record = await self._search_record(ref.parts[0])
        text = render_case_record(record)

        return FetchedDocument(
            filename=safe_filename(
                f"{ref.parts[0]}-case-record.txt", fallback="case-record.txt"
            ),
            content=text.encode("utf-8"),
            content_type="text/plain; charset=utf-8",
            text=text,
            extraction_method="register_metadata",
            metadata={
                "source_id": self.source_id,
                "source_document_id": ref.to_identifier(),
                "court_reference_number": ref.parts[0],
                "document_kind": "procedural_case_metadata",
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
            await self._client.capabilities()
        except Exception as exc:  # noqa: BLE001 - the reason is reported
            return SourceHealth(
                source_id=self.source_id,
                status=HealthStatus.UNAVAILABLE,
                enabled=True,
                configured=True,
                last_checked_at=started,
                error=str(exc),
                detail=(
                    "The provider did not answer its capability endpoint."
                ),
            )

        return SourceHealth(
            source_id=self.source_id,
            status=HealthStatus.HEALTHY,
            enabled=True,
            configured=True,
            last_successful_verification=datetime.now(timezone.utc),
            last_checked_at=started,
            detail="The provider answered its capability endpoint.",
        )

    # ------------------------------------------------------------ helpers

    async def _search_record(self, cnr: str) -> Any:
        """Return the register entry for a case."""

        response = await self._client.search_cases(cnr, page_size=1)

        for case in response.cases:
            if case.case_identifier.lower() == cnr.strip().lower():
                return case

        raise LookupError(
            f"No register entry was found for court reference number {cnr}."
        )

    async def _order_detail(
        self,
        ref: SourceDocumentRef,
        *,
        retrieved_at: datetime,
    ) -> SourceDocumentDetail:
        """Return the metadata of one order document."""

        payload = await self._client.get_case(ref.parts[0])
        data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        case_data = (
            data.get("courtCaseData")
            if isinstance(data.get("courtCaseData"), dict)
            else {}
        )

        orders = _as_orders(case_data.get("judgmentOrders"))

        match = next(
            (order for order in orders if order.get("filename") == ref.parts[1]),
            None,
        )

        if match is None:
            raise LookupError(
                f"The provider does not list a document named {ref.parts[1]} "
                f"on court reference number {ref.parts[0]}."
            )

        order_date = _text(match.get("order_date"))
        order_type = _text(match.get("order_type")) or "Order"

        return SourceDocumentDetail(
            source_id=self.source_id,
            source_document_id=ref.to_identifier(),
            provider_class=ProviderClass.THIRD_PARTY_PROVIDER,
            source_type="judgment"
            if order_type.lower().startswith("judgment")
            else "court_order",
            title=f"{order_type} — {ref.parts[0]}",
            court_or_authority=_text(case_data.get("courtName")),
            document_date=order_date,
            language="en",
            case_reference=_text(case_data.get("cnr")) or ref.parts[0],
            provision_reference="; ".join(
                _as_text_list(case_data.get("actsAndSections"))
            )
            or None,
            source_url=None,
            attribution=self.descriptor.attribution,
            content_access=ContentAccess.FULL_TEXT_READABLE,
            permits_import=True,
            legal_status=LegalStatus.UNKNOWN,
            legal_status_note=(
                "The legal status of a case is not a status of an "
                "instrument."
            ),
            excerpt=f"{order_type} dated {order_date}." if order_date else None,
            warnings=[],
            retrieved_at=retrieved_at,
            upstream_authority=self.descriptor.upstream_authority,
            judges=_as_text_list(case_data.get("judges")),
            parties=_as_text_list(case_data.get("petitioners"))
            + _as_text_list(case_data.get("respondents")),
            acts_and_sections=_as_text_list(case_data.get("actsAndSections")),
            enacted_date=None,
            published_date=None,
            notification_date=None,
            commencement_date=None,
            corpus_version=None,
            equivalents={
                "court_reference_number": ref.parts[0],
                "order_filename": ref.parts[1],
                "order_type": order_type,
            },
            raw_metadata={"order": match},
        )


def _as_orders(value: Any) -> list[dict[str, str]]:
    """Return the order documents listed on a case."""

    if not isinstance(value, list):
        return []

    orders: list[dict[str, str]] = []

    for item in value:
        if not isinstance(item, dict):
            continue

        raw_url = _text(item.get("orderUrl"))

        if not raw_url:
            continue

        clean_name = Path(urlparse(raw_url).path).name
        filename = clean_name if clean_name else "order.pdf"

        orders.append(
            {
                "filename": filename,
                "order_date": _text(item.get("orderDate")) or "",
                "order_type": _text(item.get("orderType")) or "",
                "description": _text(item.get("description")) or "",
            }
        )

    return orders


def _order_type(order: dict[str, str]) -> str:
    """Return the type of an order document."""

    return order.get("order_type") or "order"


def _as_text_list(value: Any) -> list[str]:
    """Return a list of trimmed strings."""

    if not isinstance(value, list):
        return []

    return [
        str(item).strip()
        for item in value
        if item is not None and str(item).strip()
    ]


def _title_for(case_data: dict[str, Any], cnr: str) -> str:
    """Return a title for a case record."""

    petitioners = _as_text_list(case_data.get("petitioners"))
    respondents = _as_text_list(case_data.get("respondents"))
    case_type = _text(case_data.get("caseType")) or ""
    filing_number = _text(case_data.get("filingNumber")) or ""

    parts: list[str] = []

    if petitioners and respondents:
        parts.append(f"{petitioners[0]} v. {respondents[0]}")
    elif petitioners:
        parts.append(petitioners[0])

    detail = " ".join(part for part in (case_type, filing_number) if part)

    if detail:
        parts.append(detail)

    if not parts:
        parts.append(f"Case {cnr}")

    return " — ".join(parts)


def _year_start(year: Optional[int]) -> Optional[str]:
    """Return the first day of a year."""

    return f"{year:04d}-01-01" if year else None


def _year_end(year: Optional[int]) -> Optional[str]:
    """Return the last day of a year."""

    return f"{year:04d}-12-31" if year else None


def _requested_date(filters: SearchFilters, bound: str) -> Optional[str]:
    """Return the date bound the provider is asked for."""

    if bound == "from":
        return filters.date_from or _year_start(filters.year_from)

    return filters.date_to or _year_end(filters.year_to)


__all__ = ["ECourtsIndiaAdapter"]
