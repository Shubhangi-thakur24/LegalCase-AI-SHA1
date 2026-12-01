"""Reusable official legal document resolution, extraction, verification, and persistence service."""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urljoin, urlparse
import uuid

import httpx
import pymupdf
from bs4 import BeautifulSoup
from PIL import Image
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.database.models.library_catalog import LibraryCatalogDocument
from backend.documents.chunker import chunk_text
from backend.documents.normalizer import normalize_text
from backend.documents.ocr_engine import extract_image_object
from backend.documents.storage import store_resolved_document_bytes
from backend.web_research.security import (
    SecurityError,
    classify_source_domain,
    is_official_gov_host,
    safe_fetch_document,
)

logger = logging.getLogger(__name__)

MIN_NATIVE_TEXT_CHARS = 15
DEFAULT_MAX_PAGES = 250
# Deterministic namespace for mapping string doc_ids to UUIDs in Qdrant.
_QDRANT_NS = uuid.UUID("7f3d5c2e-9a1b-4e8d-9b2a-1c3d4e5f6a7b")

_CITATION_RE = re.compile(
    r"(?:\(\d{4}\)\s*\d+\s*SCC\s*\d+|\[\d{4}\]\s*\d+\s*SCR\s*\d+|\bAIR\s+\d{4}\s+SC\s+\d+|\b\d{4}\s+INSC\s+\d+|\b\d{4}\s*\(\d+\)\s*SCC\s*\d+)",
    re.IGNORECASE,
)
_CASE_NO_RE = re.compile(
    r"\b(?:Writ\s+Petition|Civil\s+Appeal|Criminal\s+Appeal|SLP|Special\s+Leave\s+Petition|W\.?P\.?\s*\([A-Za-z]+\)|Crl\.?\s*A\.?|C\.?A\.?)\s*(?:\([A-Za-z.]+\))?\s*(?:No\.?|Nos\.?)?\s*\d+(?:\s*[-/]\s*\d+)?\s*(?:of\s+\d{4}|\(\d{4}\)|/\d{4})?\b",
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r"\b(?:\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[,.]?\s+\d{4}|\d{1,2}[-/]\d{1,2}[-/]\d{4}|\d{4}-\d{2}-\d{2})\b",
    re.IGNORECASE,
)
_PROVISION_RE = re.compile(
    r"\b(?:Article\s+\d+[A-Z]?(?:\(\d+\))?|Section\s+\d+[A-Z]?(?:\(\d+\))?\s+(?:of\s+(?:the\s+)?)?(?:IPC|CrPC|CPC|BNS|BNSS|BSA|IEA|NI\s+Act|Constitution))\b",
    re.IGNORECASE,
)
_BENCH_RE = re.compile(
    r"(?:(?:CORAM|BENCH)\s*:\s*[^\n]{3,160}|HON['’]BLE\s+(?:MR\.|MS\.|DR\.|CHIEF)?\s*JUSTICE[^\n]{3,160})",
    re.IGNORECASE,
)
_CAPTCHA_HINTS = (
    "captcha",
    "verify you are human",
    "g-recaptcha",
    "hcaptcha",
    "cf-turnstile",
    "attention required! | cloudflare",
    "just a moment...",
    "access denied",
    "bot protection",
)
_LOW_AUTHORITY_DOMAINS = (
    "wikipedia.org",
    "translate.google.com",
    "youtube.com",
    "facebook.com",
    "twitter.com",
    "x.com",
    "quora.com",
)


def make_doc_id(url: str, content_hash: str | None = None) -> str:
    """Create a stable, URL-safe common document ID across Research, Library, and Qdrant."""
    seed = content_hash or hashlib.sha256(url.strip().encode("utf-8")).hexdigest()
    return f"doc_{seed[:24]}"


def doc_id_to_qdrant_uuid(doc_id: str, suffix: str = "") -> uuid.UUID:
    return uuid.uuid5(_QDRANT_NS, f"{doc_id}:{suffix}")


@dataclass
class ResolvedDocument:
    doc_id: str
    title: str
    original_url: str
    resolved_document_url: Optional[str] = None
    canonical_url: Optional[str] = None
    resource_kind: str = "UNAVAILABLE_RESOURCE"
    source_classification: str = "UNVERIFIED"
    retrieval_status: str = "DISCOVERED"
    availability_message: str = "Document discovered."
    source_domain: str = ""
    court: Optional[str] = None
    case_number: Optional[str] = None
    citation: Optional[str] = None
    judgment_date: Optional[str] = None
    bench: Optional[str] = None
    parties: Optional[str] = None
    provisions: list[str] = field(default_factory=list)
    language: str = "en"
    mime_type: Optional[str] = None
    http_status: Optional[int] = None
    page_count: Optional[int] = None
    full_text: str = ""
    pages_text: list[dict[str, Any]] = field(default_factory=list)
    raw_bytes: Optional[bytes] = None
    file_extension: Optional[str] = None
    storage_path: Optional[str] = None
    content_hash: Optional[str] = None
    extraction_method: str = "none"
    ocr_used: bool = False
    truncated: bool = False
    processing_errors: list[str] = field(default_factory=list)
    discovered_pdf_links: list[str] = field(default_factory=list)
    retrieval_timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "court": self.court,
            "case_number": self.case_number,
            "citation": self.citation,
            "judgment_date": self.judgment_date,
            "bench": self.bench,
            "parties": self.parties,
            "provisions": self.provisions,
            "source_domain": self.source_domain,
            "original_url": self.original_url,
            "resolved_document_url": self.resolved_document_url,
            "source_classification": self.source_classification,
            "retrieval_status": self.retrieval_status,
            "availability_message": self.availability_message,
            "resource_kind": self.resource_kind,
            "mime_type": self.mime_type,
            "page_count": self.page_count,
            "language": self.language,
            "ocr_used": self.ocr_used,
            "truncated": self.truncated,
            "has_readable_document": self.retrieval_status in {"VERIFIED", "PARTIALLY_EXTRACTED"} and bool(self.full_text.strip()),
            "has_original_file": bool(self.storage_path),
            "reader_url": f"/api/v1/library/documents/{self.doc_id}",
            "file_url": f"/api/v1/library/documents/{self.doc_id}/file" if self.storage_path else None,
            "retrieval_timestamp": self.retrieval_timestamp,
            "processing_errors": self.processing_errors,
        }


class DocumentResolutionService:
    """Resolves, downloads, extracts, verifies, persists, and indexes legal documents."""

    def __init__(self, timeout_seconds: int = 25, max_pages: int = DEFAULT_MAX_PAGES) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_pages = max_pages

    # ------------------------------------------------------------------ URL & link discovery
    def detect_document_type(
        self,
        url: str,
        content_type: Optional[str] = None,
        body: Optional[bytes] = None,
    ) -> str:
        """Detect actual payload type using magic bytes, Content-Type, and URL."""
        if body:
            head = body[:16].lstrip()
            if head.startswith(b"%PDF-"):
                return "application/pdf"
        ct = (content_type or "").split(";", 1)[0].strip().lower()
        if ct in {"application/pdf", "application/x-pdf"}:
            return "application/pdf"
        if ct in {"text/html", "application/xhtml+xml"}:
            return "text/html"
        if ct == "text/plain":
            return "text/plain"
        path = urlparse(url).path.lower()
        if path.endswith(".pdf"):
            return "application/pdf"
        if body:
            sample = body[:1024].decode("utf-8", errors="ignore").lower()
            if "<html" in sample or "<!doctype html" in sample:
                return "text/html"
        return ct or "application/octet-stream"

    def resolve_canonical_url(self, url: str, html: Optional[str] = None) -> str:
        """Resolve canonical URL from <link rel='canonical'> when present."""
        if not html:
            return url
        try:
            soup = BeautifulSoup(html, "html.parser")
            link = soup.find("link", rel=lambda v: v and "canonical" in str(v).lower())
            href = link.get("href") if link else None
            if isinstance(href, str) and href.strip():
                candidate = urljoin(url, href.strip())
                parsed = urlparse(candidate)
                if parsed.scheme in {"http", "https"} and parsed.hostname:
                    return candidate
        except Exception:
            pass
        return url

    def discover_pdf_links(self, html: str, base_url: str) -> list[str]:
        """Discover downloadable PDF links from an official court/statute/repository HTML page."""
        if not html:
            return []
        soup = BeautifulSoup(html, "html.parser")
        candidates: list[tuple[int, str]] = []
        seen: set[str] = set()

        def _add(raw_url: str, score: int) -> None:
            full = urljoin(base_url, raw_url.strip())
            parsed = urlparse(full)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                return
            if full in seen:
                return
            seen.add(full)
            candidates.append((score, full))

        # 1. Citation PDF meta tag
        for meta in soup.find_all("meta", attrs={"name": re.compile(r"citation_pdf_url", re.I)}):
            content = meta.get("content")
            if isinstance(content, str) and content.strip():
                _add(content, 100)

        # 2. Scope search to main content first to avoid global header/nav circulars
        main_node = (
            soup.find("main")
            or soup.find("article")
            or soup.find(id=re.compile(r"main|content|primary", re.I))
            or soup.find(class_=re.compile(r"entry-content|judgment|document|bitstream", re.I))
            or soup
        )

        # Remove obvious nav/header/footer noise inside container
        for tag in main_node.find_all(["nav", "header", "footer"]):
            tag.decompose()

        for el in main_node.find_all(["iframe", "embed", "object"]):
            src = el.get("src") or el.get("data")
            if isinstance(src, str) and (".pdf" in src.lower() or "bitstream" in src.lower()):
                _add(src, 90)

        for a in main_node.find_all("a", href=True):
            href = str(a["href"]).strip()
            href_l = href.lower()
            label = a.get_text(" ", strip=True).lower()
            is_pdf_href = (
                ".pdf" in href_l
                or "/bitstream/" in href_l
                or "getjudgment" in href_l
                or "downloadpdf" in href_l
                or ("pdf" in label and any(k in href_l for k in ("download", "view", "doc", "order", "judgment")))
            )
            if not is_pdf_href:
                continue
            score = 50
            if any(k in label for k in ("judgment", "order", "view", "download", "full text", "act")):
                score += 25
            if any(k in href_l for k in ("upload", "judgment", "order", "bitstream", "acts")):
                score += 15
            if any(k in href_l for k in ("circular", "notice", "tender", "vacancy", "calendar")):
                score -= 40
            _add(href, score)

        candidates.sort(key=lambda pair: pair[0], reverse=True)
        return [url for _, url in candidates]

    async def resolve_document_url(self, url: str) -> tuple[str, str]:
        """Classify initial resource kind and return (resource_kind, url)."""
        parsed = urlparse(url.strip())
        host = (parsed.hostname or "").lower()
        path = parsed.path.lower()
        if path.endswith(".pdf"):
            return "DIRECT_PDF", url.strip()
        if host.endswith("indiankanoon.org"):
            if path.startswith("/search"):
                return "CASE_METADATA_PAGE", url.strip()
            return "SECONDARY_DOCUMENT", url.strip()
        if is_official_gov_host(host):
            if ("ecourts" in host and ("cnr=" in parsed.query.lower() or "status" in path)) or path.rstrip("/") in {"", "/hi", "/en"}:
                return "CASE_METADATA_PAGE", url.strip()
            return "COURT_ORDER_PAGE", url.strip()
        return "HTML_JUDGMENT", url.strip()

    # ------------------------------------------------------------------ Fetching
    async def fetch_document(
        self,
        url: str,
        *,
        client: Optional[httpx.AsyncClient] = None,
    ) -> dict[str, Any]:
        """Fetch a URL safely with redirect, MIME, size, and CAPTCHA/block detection."""
        owns_client = client is None
        if owns_client:
            client = httpx.AsyncClient(timeout=self.timeout_seconds)
        assert client is not None
        try:
            response, final_url, body = await safe_fetch_document(
                url,
                client=client,
                timeout_seconds=self.timeout_seconds,
                allow_binary=True,
                require_https=False,
            )
            status_code = response.status_code
            ct = response.headers.get("content-type", "")
            detected_mime = self.detect_document_type(final_url, ct, body)

            if status_code in {401, 403, 404, 410, 451} or status_code >= 500:
                return {
                    "ok": False,
                    "status_code": status_code,
                    "final_url": final_url,
                    "mime_type": detected_mime,
                    "error": f"Source returned HTTP {status_code}.",
                    "blocked": status_code in {401, 403, 451},
                }

            if detected_mime != "application/pdf":
                text_probe = body[:8192].decode("utf-8", errors="ignore").lower()
                if any(hint in text_probe for hint in _CAPTCHA_HINTS) and len(body) < 120_000:
                    return {
                        "ok": False,
                        "status_code": status_code,
                        "final_url": final_url,
                        "mime_type": detected_mime,
                        "error": "Source requires CAPTCHA or anti-bot verification; automated bypass is disabled.",
                        "blocked": True,
                    }

            return {
                "ok": True,
                "status_code": status_code,
                "final_url": final_url,
                "mime_type": detected_mime,
                "body": body,
            }
        except SecurityError as exc:
            return {"ok": False, "status_code": None, "final_url": url, "error": f"Blocked by security policy: {exc}", "blocked": True}
        except httpx.TimeoutException:
            return {"ok": False, "status_code": None, "final_url": url, "error": "Download timed out.", "blocked": False}
        except Exception as exc:
            return {"ok": False, "status_code": None, "final_url": url, "error": f"Fetch error: {type(exc).__name__}: {exc}", "blocked": False}
        finally:
            if owns_client:
                await client.aclose()

    # ------------------------------------------------------------------ PDF + OCR extraction
    def _extract_legal_metadata_from_text(self, text: str) -> dict[str, Any]:
        head = text[:8000]
        citation_m = _CITATION_RE.search(head)
        case_no_m = _CASE_NO_RE.search(head)
        date_m = _DATE_RE.search(head)
        bench_m = _BENCH_RE.search(head)
        provisions = list(dict.fromkeys(m.group(0).strip() for m in _PROVISION_RE.finditer(text[:30000])))[:12]

        court = None
        head_l = head.lower()
        if "supreme court of india" in head_l or "reportable" in head_l and "supreme court" in head_l:
            court = "Supreme Court of India"
        else:
            hc_m = re.search(r"High\s+Court\s+of\s+[A-Za-z\s]+?(?=\n|,|\.)", head, re.I)
            if hc_m:
                court = hc_m.group(0).strip()[:120]

        has_devanagari = bool(re.search(r"[\u0900-\u097F]", text[:4000]))
        has_latin = bool(re.search(r"[A-Za-z]", text[:4000]))
        lang = "mixed" if (has_devanagari and has_latin) else ("hi" if has_devanagari else "en")

        return {
            "citation": citation_m.group(0).strip() if citation_m else None,
            "case_number": case_no_m.group(0).strip() if case_no_m else None,
            "judgment_date": date_m.group(0).strip() if date_m else None,
            "bench": re.sub(r"\s+", " ", bench_m.group(0)).strip()[:300] if bench_m else None,
            "court": court,
            "provisions": provisions,
            "language": lang,
        }

    def run_ocr_if_required(
        self,
        pdf_doc: pymupdf.Document,
        page_numbers: list[int],
        *,
        language: str = "eng+hin",
        dpi: int = 200,
    ) -> tuple[dict[int, str], list[str]]:
        """Run OCR only on PDF pages that lack native text."""
        ocr_texts: dict[int, str] = {}
        errors: list[str] = []
        for page_num in page_numbers:
            try:
                page = pdf_doc.load_page(page_num - 1)
                rect = page.rect
                if (rect.width * (dpi / 72.0)) * (rect.height * (dpi / 72.0)) > 40_000_000:
                    errors.append(f"Page {page_num} skipped OCR (dimensions too large).")
                    continue
                pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
                with Image.open(io.BytesIO(pix.tobytes("png"))) as img:
                    res = extract_image_object(img, language=language, source=f"page-{page_num}")
                ocr_texts[page_num] = normalize_text(res.text)
            except Exception as exc:
                errors.append(f"OCR failed on page {page_num}: {type(exc).__name__}")
                break
        return ocr_texts, errors

    def extract_pdf_text(self, pdf_bytes: bytes, *, language: str = "eng+hin") -> dict[str, Any]:
        """Extract native text per page from PDF bytes, falling back to OCR per page when scanned."""
        if not pdf_bytes.lstrip().startswith(b"%PDF-"):
            raise ValueError("Invalid PDF signature (missing %PDF- header).")

        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf_doc:
            if pdf_doc.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported.")
            total_pages = len(pdf_doc)
            if total_pages == 0:
                raise ValueError("PDF contains zero pages.")

            limit = min(total_pages, self.max_pages)
            truncated = total_pages > self.max_pages
            pages_text: list[dict[str, Any]] = []
            pages_needing_ocr: list[int] = []

            for pno in range(1, limit + 1):
                raw_page = pdf_doc[pno - 1].get_text("text") or ""
                norm_page = normalize_text(raw_page)
                pages_text.append({"page_number": pno, "text": norm_page, "method": "native"})
                if len(norm_page.strip()) < MIN_NATIVE_TEXT_CHARS:
                    pages_needing_ocr.append(pno)

            ocr_used = False
            errors: list[str] = []
            if pages_needing_ocr:
                ocr_map, ocr_errs = self.run_ocr_if_required(pdf_doc, pages_needing_ocr, language=language)
                errors.extend(ocr_errs)
                for entry in pages_text:
                    pno = entry["page_number"]
                    if pno in ocr_map and ocr_map[pno].strip():
                        entry["text"] = ocr_map[pno]
                        entry["method"] = "ocr"
                        ocr_used = True

            combined_text = "\n\n".join(
                f"[Page {p['page_number']}]\n{p['text']}" if p["text"].strip() else ""
                for p in pages_text
            ).strip()

            raw_meta = pdf_doc.metadata or {}
            extracted_meta = self._extract_legal_metadata_from_text(combined_text)
            return {
                "title": (raw_meta.get("title") or "").strip() or None,
                "page_count": total_pages,
                "pages_text": pages_text,
                "full_text": combined_text,
                "truncated": truncated,
                "ocr_used": ocr_used,
                "extraction_method": "hybrid_ocr" if ocr_used else "native_pdf",
                "errors": errors,
                **extracted_meta,
            }

    # ------------------------------------------------------------------ HTML extraction
    def extract_html_content(self, html_bytes: bytes, url: str) -> dict[str, Any]:
        """Source-aware parser for court, statute, and legal repository HTML pages."""
        html = html_bytes.decode("utf-8", errors="replace")
        soup = BeautifulSoup(html, "html.parser")
        canonical = self.resolve_canonical_url(url, html)
        pdf_links = self.discover_pdf_links(html, url)

        host = (urlparse(url).hostname or "").lower()
        title_el = soup.find("h1") or soup.find("title")
        title = title_el.get_text(" ", strip=True) if title_el else None

        # Remove clutter before extracting main judgment body
        for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form", "noscript"]):
            tag.decompose()
        for sel in (".ad_doc", ".doc_research", ".ik_banner", ".right_sidebar", ".hidden_text", ".doc_cite_count", ".searchbox", ".breadcrumb"):
            for node in soup.select(sel):
                node.decompose()

        if host.endswith("indiankanoon.org"):
            body_el = soup.find("div", class_="judgments") or soup.find("div", class_="doc_content") or soup.find("article") or soup
            court_el = soup.find("div", class_="docsource_main") or soup.find("div", class_="docsource")
            court = court_el.get_text(" ", strip=True) if court_el else None
        elif "sci.gov.in" in host or "ecourts.gov.in" in host:
            body_el = soup.find("main") or soup.find("article") or soup.find(id="main") or soup
            court = "Supreme Court of India" if "sci.gov.in" in host or "/kbj" in url.lower() else "eCourts India"
        elif "indiacode" in host:
            body_el = soup.find("div", class_="item-page-field-wrapper") or soup.find("main") or soup
            court = "India Code (Ministry of Law and Justice)"
        else:
            body_el = soup.find("article") or soup.find("main") or soup.find(class_=re.compile(r"judgment|content|post-content", re.I)) or soup
            court = None

        raw_text = body_el.get_text("\n", strip=True) if body_el else ""
        full_text = normalize_text(raw_text)
        extracted_meta = self._extract_legal_metadata_from_text(full_text)

        # Split long HTML into logical ~3000-char sections/pages for consistent reader navigation
        pages_text: list[dict[str, Any]] = []
        if full_text:
            paragraphs = [p.strip() for p in re.split(r"\n{2,}", full_text) if p.strip()]
            buf: list[str] = []
            buf_len = 0
            pno = 1
            for para in paragraphs:
                buf.append(para)
                buf_len += len(para)
                if buf_len >= 2800:
                    pages_text.append({"page_number": pno, "text": "\n\n".join(buf), "method": "html"})
                    pno += 1
                    buf, buf_len = [], 0
            if buf:
                pages_text.append({"page_number": pno, "text": "\n\n".join(buf), "method": "html"})

        return {
            "title": title,
            "canonical_url": canonical,
            "court": court or extracted_meta.get("court"),
            "case_number": extracted_meta.get("case_number"),
            "citation": extracted_meta.get("citation"),
            "judgment_date": extracted_meta.get("judgment_date"),
            "bench": extracted_meta.get("bench"),
            "provisions": extracted_meta.get("provisions", []),
            "language": extracted_meta.get("language", "en"),
            "full_text": full_text,
            "pages_text": pages_text,
            "page_count": len(pages_text) or 1,
            "pdf_links": pdf_links,
        }

    # ------------------------------------------------------------------ Verification
    def verify_document_metadata(self, doc: ResolvedDocument) -> ResolvedDocument:
        """Verify integrity, source classification, and retrieval status honestly."""
        host = (urlparse(doc.resolved_document_url or doc.original_url).hostname or "").lower()
        doc.source_domain = host

        if doc.retrieval_status in {"UNAVAILABLE", "FAILED"}:
            if any(host == d or host.endswith("." + d) for d in _LOW_AUTHORITY_DOMAINS):
                doc.source_classification = "UNVERIFIED"
            return doc

        text_len = len((doc.full_text or "").strip())
        if text_len < 80:
            doc.retrieval_status = "UNAVAILABLE"
            doc.source_classification = "UNVERIFIED"
            doc.availability_message = "Original document could not be extracted (insufficient readable text)."
            return doc

        # Source classification: never treat non-authoritative sites or failed integrity as official
        if any(host == d or host.endswith("." + d) for d in _LOW_AUTHORITY_DOMAINS):
            doc.source_classification = "UNVERIFIED"
        else:
            doc.source_classification = classify_source_domain(doc.resolved_document_url or doc.original_url)

        # Verify integrity before marking VERIFIED
        if doc.mime_type == "application/pdf":
            if not (doc.raw_bytes and doc.raw_bytes.lstrip().startswith(b"%PDF-")) or not doc.page_count:
                doc.retrieval_status = "FAILED"
                doc.source_classification = "UNVERIFIED"
                doc.availability_message = "PDF failed integrity verification."
                return doc

        if doc.truncated or doc.processing_errors:
            doc.retrieval_status = "PARTIALLY_EXTRACTED"
            doc.availability_message = "Partial extraction completed."
        elif doc.resource_kind == "CASE_METADATA_PAGE" and doc.mime_type != "application/pdf":
            doc.retrieval_status = "PARTIALLY_EXTRACTED"
            doc.availability_message = "Search/metadata listing page only; original judgment PDF not directly linked."
        elif text_len < 400 and doc.resource_kind in {"CASE_METADATA_PAGE", "COURT_ORDER_PAGE"}:
            doc.retrieval_status = "PARTIALLY_EXTRACTED"
            doc.availability_message = "Original judgment PDF unavailable; only case page metadata extracted."
        else:
            doc.retrieval_status = "VERIFIED"
            if doc.source_classification == "OFFICIAL_PRIMARY":
                doc.availability_message = "Official document available and extracted."
            elif doc.source_classification == "AUTHORIZED_REPOSITORY":
                doc.availability_message = "Extracted from authorized legal repository."
            elif doc.source_classification == "SECONDARY_SOURCE":
                doc.availability_message = "Secondary source only (full text extracted)."
            else:
                doc.availability_message = "Extracted from external web source (unverified provenance)."

        return doc

    async def _try_tavily_extract(self, url: str) -> Optional[str]:
        """Attempt Tavily Extract API when direct HTML fetch is sparse or blocked by JS rendering."""
        try:
            from backend.web_research.connectors.tavily_search import TavilySearchConnector

            connector = TavilySearchConnector(enabled=True)
            fetched = await connector.fetch(url)
            if not fetched.access_failed and fetched.content and len(fetched.content.strip()) >= 120:
                return normalize_text(fetched.content)
        except Exception as exc:
            logger.debug("Tavily extract fallback skipped for %s: %s", url, type(exc).__name__)
        return None

    async def resolve_ecourts_case(
        self,
        ecourts_client: Any,
        cnr: str,
        *,
        title: Optional[str] = None,
        language: str = "eng+hin",
    ) -> ResolvedDocument:
        """Fetch an eCourtsIndia Partner API case and its actual order PDF or extracted markdown."""
        clean_cnr = re.sub(r"[^A-Z0-9]", "", (cnr or "").upper())
        ref_url = f"https://services.ecourts.gov.in/ecourtindia_v6/?cnr={clean_cnr}" if clean_cnr else ""
        doc = ResolvedDocument(
            doc_id=f"ecourts:case:{clean_cnr}",
            title=(title or f"eCourts Case {clean_cnr}")[:500],
            original_url=ref_url,
            resolved_document_url=ref_url,
            resource_kind="COURT_ORDER_PAGE",
            source_classification="AUTHORIZED_REPOSITORY",
            source_domain="webapi.ecourtsindia.com",
            case_number=clean_cnr,
            citation=clean_cnr,
        )
        if not clean_cnr or ecourts_client is None or not getattr(ecourts_client.config, "is_available", False):
            doc.retrieval_status = "UNAVAILABLE"
            doc.availability_message = "Original document content is not available from the connected source."
            return doc

        try:
            raw = await ecourts_client.get_case(clean_cnr)
            data = raw.get("data") if isinstance(raw.get("data"), dict) else raw
            case_data = data.get("courtCaseData") if isinstance(data.get("courtCaseData"), dict) else data
            record = ecourts_client.normalize_case(case_data)
            parties = " v. ".join(
                part for part in (", ".join(record.petitioners[:2]), ", ".join(record.respondents[:2])) if part
            )
            doc.title = (title or parties or record.registration_number or clean_cnr)[:500]
            doc.court = record.court_name or "eCourts Partner Record"
            doc.case_number = record.registration_number or record.filing_number or clean_cnr
            doc.judgment_date = record.decision_date or record.filing_date
            doc.bench = ", ".join(record.judges[:4]) if record.judges else None
            doc.parties = parties or None
            doc.provisions = list(record.acts_and_sections[:10])

            # 1. Extract order filenames from judgmentOrders / interimOrders
            order_filenames: list[str] = []
            for key in ("judgmentOrders", "interimOrders", "orders"):
                entries = case_data.get(key) or data.get(key) or []
                if isinstance(entries, list):
                    for entry in entries:
                        if isinstance(entry, dict):
                            fname = entry.get("orderUrl") or entry.get("filename") or entry.get("fileName")
                            if isinstance(fname, str) and fname.strip():
                                order_filenames.append(fname.strip())

            # 2. Try fetching the actual PDF via /api/partner/case/{cnr}/order/{filename}
            for fname in order_filenames[:2]:
                try:
                    pdf_bytes, ctype = await ecourts_client.get_order_pdf(clean_cnr, fname)
                    if pdf_bytes and pdf_bytes.lstrip().startswith(b"%PDF-"):
                        pdf_data = await asyncio.to_thread(self.extract_pdf_text, pdf_bytes, language=language)
                        doc.raw_bytes = pdf_bytes
                        doc.mime_type = "application/pdf"
                        doc.file_extension = ".pdf"
                        doc.content_hash = hashlib.sha256(pdf_bytes).hexdigest()
                        doc.full_text = pdf_data["full_text"]
                        doc.pages_text = pdf_data["pages_text"]
                        doc.page_count = pdf_data["page_count"]
                        doc.truncated = pdf_data["truncated"]
                        doc.ocr_used = pdf_data["ocr_used"]
                        doc.extraction_method = pdf_data["extraction_method"]
                        doc.processing_errors.extend(pdf_data.get("errors") or [])
                        doc.retrieval_status = "PARTIALLY_EXTRACTED" if (doc.truncated or doc.processing_errors) else "VERIFIED"
                        doc.availability_message = (
                            "Original court order PDF retrieved and extracted via eCourtsIndia Partner API."
                            if doc.retrieval_status == "VERIFIED"
                            else "Original court order PDF retrieved (partial text extraction)."
                        )
                        return doc
                except Exception as exc:
                    logger.debug("eCourts order PDF %s/%s failed: %s", clean_cnr, fname, type(exc).__name__)

            # 3. Check embedded files.files markdownContent or /order-md/{filename}
            files_container = data.get("files") or case_data.get("files") or []
            file_items = (
                files_container.get("files")
                if isinstance(files_container, dict)
                else (files_container if isinstance(files_container, list) else [])
            )
            md_parts = [
                normalize_text(str(f.get("markdownContent")))
                for f in file_items
                if isinstance(f, dict) and str(f.get("markdownContent") or "").strip()
            ]
            if not md_parts and order_filenames:
                for fname in order_filenames[:2]:
                    try:
                        md_res = await ecourts_client.get_order_markdown(clean_cnr, fname)
                        md_data = md_res.get("data") if isinstance(md_res.get("data"), dict) else md_res
                        md_txt = md_data.get("markdown") or md_data.get("markdownContent") or md_data.get("text")
                        if isinstance(md_txt, str) and md_txt.strip():
                            md_parts.append(normalize_text(md_txt))
                        elif isinstance(md_data.get("pdfBase64"), str) and md_data["pdfBase64"].strip():
                            import base64
                            raw_pdf = base64.b64decode(md_data["pdfBase64"])
                            if raw_pdf.lstrip().startswith(b"%PDF-"):
                                pdf_data = await asyncio.to_thread(self.extract_pdf_text, raw_pdf, language=language)
                                doc.raw_bytes = raw_pdf
                                doc.mime_type = "application/pdf"
                                doc.file_extension = ".pdf"
                                doc.content_hash = hashlib.sha256(raw_pdf).hexdigest()
                                doc.full_text = pdf_data["full_text"]
                                doc.pages_text = pdf_data["pages_text"]
                                doc.page_count = pdf_data["page_count"]
                                doc.ocr_used = pdf_data["ocr_used"]
                                doc.extraction_method = pdf_data["extraction_method"]
                                doc.retrieval_status = "VERIFIED"
                                doc.availability_message = "Original court order PDF retrieved via eCourtsIndia Partner API."
                                return doc
                    except Exception:
                        continue

            if md_parts:
                combined = "\n\n".join(md_parts)
                doc.mime_type = "text/plain"
                doc.file_extension = ".txt"
                doc.raw_bytes = combined.encode("utf-8")
                doc.content_hash = hashlib.sha256(doc.raw_bytes).hexdigest()
                doc.full_text = combined
                doc.pages_text = [{"page_number": i + 1, "text": part, "method": "ecourts_markdown"} for i, part in enumerate(md_parts)]
                doc.page_count = len(doc.pages_text)
                doc.extraction_method = "ecourts_markdown"
                doc.retrieval_status = "VERIFIED"
                doc.availability_message = "Extracted court order text retrieved via eCourtsIndia Partner API."
                return doc

            doc.retrieval_status = "UNAVAILABLE"
            doc.availability_message = "Original document content is not available from the connected source."
            return doc
        except Exception as exc:
            doc.retrieval_status = "UNAVAILABLE"
            doc.processing_errors.append(f"eCourts case fetch failed: {type(exc).__name__}")
            doc.availability_message = "Original document content is not available from the connected source."
            return doc

    # ------------------------------------------------------------------ End-to-end Resolution
    async def resolve_and_extract(
        self,
        url: str,
        *,
        title: Optional[str] = None,
        snippet: Optional[str] = None,
        language: str = "eng+hin",
    ) -> ResolvedDocument:
        """Resolve a search result URL to its actual document, download, extract, and verify."""
        clean_url = (url or "").strip()
        doc = ResolvedDocument(
            doc_id=make_doc_id(clean_url),
            title=(title or clean_url)[:500],
            original_url=clean_url,
            source_domain=(urlparse(clean_url).hostname or "").lower(),
            retrieval_status="RESOLVING",
        )
        if not clean_url:
            doc.retrieval_status = "UNAVAILABLE"
            doc.availability_message = "Original document URL is missing."
            return doc

        resource_kind, target_url = await self.resolve_document_url(clean_url)
        doc.resource_kind = resource_kind
        doc.retrieval_status = "DOWNLOADING"

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            fetched = await self.fetch_document(target_url, client=client)
            if not fetched.get("ok"):
                if not fetched.get("blocked") and not target_url.lower().endswith(".pdf"):
                    tavily_text = await self._try_tavily_extract(target_url)
                    if tavily_text:
                        meta = self._extract_legal_metadata_from_text(tavily_text)
                        doc.resolved_document_url = target_url
                        doc.mime_type = "text/plain"
                        doc.raw_bytes = tavily_text.encode("utf-8")
                        doc.file_extension = ".txt"
                        doc.content_hash = hashlib.sha256(doc.raw_bytes).hexdigest()
                        doc.doc_id = make_doc_id(target_url, doc.content_hash)
                        doc.full_text = tavily_text
                        doc.pages_text = [{"page_number": 1, "text": tavily_text, "method": "tavily_extract"}]
                        doc.page_count = 1
                        doc.court = meta.get("court")
                        doc.case_number = meta.get("case_number")
                        doc.citation = meta.get("citation")
                        doc.judgment_date = meta.get("judgment_date")
                        doc.bench = meta.get("bench")
                        doc.provisions = meta.get("provisions", [])
                        doc.language = meta.get("language", "en")
                        doc.extraction_method = "tavily_extract"
                        return self.verify_document_metadata(doc)
                doc.http_status = fetched.get("status_code")
                doc.retrieval_status = "UNAVAILABLE"
                err = str(fetched.get("error") or "Source unavailable.")
                doc.processing_errors.append(err)
                doc.availability_message = f"Original document unavailable: {err}"
                return self.verify_document_metadata(doc)

            doc.http_status = fetched.get("status_code")
            final_url = str(fetched.get("final_url") or target_url)
            mime_type = str(fetched.get("mime_type") or "application/octet-stream")
            body: bytes = fetched["body"]

            # If HTML page contains a downloadable PDF link (e.g. sci.gov.in / High Court / India Code), follow it!
            if mime_type == "text/html":
                html_parsed = await asyncio.to_thread(self.extract_html_content, body, final_url)
                doc.canonical_url = html_parsed.get("canonical_url")
                doc.discovered_pdf_links = html_parsed.get("pdf_links", [])

                pdf_followed = False
                for pdf_url in doc.discovered_pdf_links[:3]:
                    pdf_res = await self.fetch_document(pdf_url, client=client)
                    if pdf_res.get("ok") and pdf_res.get("mime_type") == "application/pdf":
                        final_url = str(pdf_res.get("final_url") or pdf_url)
                        body = pdf_res["body"]
                        mime_type = "application/pdf"
                        doc.http_status = pdf_res.get("status_code")
                        doc.resource_kind = "DIRECT_PDF"
                        pdf_followed = True
                        break

                if not pdf_followed:
                    extracted_html_text = html_parsed.get("full_text") or ""
                    if len(extracted_html_text.strip()) < 250:
                        tavily_text = await self._try_tavily_extract(final_url)
                        if tavily_text and len(tavily_text) > len(extracted_html_text):
                            extracted_html_text = tavily_text
                            html_parsed["pages_text"] = [{"page_number": 1, "text": tavily_text, "method": "tavily_extract"}]
                            html_parsed["page_count"] = 1
                    doc.resolved_document_url = final_url
                    doc.mime_type = "text/html"
                    doc.raw_bytes = body
                    doc.file_extension = ".html"
                    doc.full_text = extracted_html_text
                    doc.pages_text = html_parsed.get("pages_text") or []
                    doc.page_count = html_parsed.get("page_count")
                    doc.court = html_parsed.get("court")
                    doc.case_number = html_parsed.get("case_number")
                    doc.citation = html_parsed.get("citation")
                    doc.judgment_date = html_parsed.get("judgment_date")
                    doc.bench = html_parsed.get("bench")
                    doc.language = html_parsed.get("language", "en")
                    doc.provisions = html_parsed.get("provisions", [])
                    doc.extraction_method = "html_parser"
                    if not doc.title or doc.title == clean_url:
                        doc.title = (html_parsed.get("title") or doc.title)[:500]
                    if doc.full_text:
                        doc.content_hash = hashlib.sha256(body).hexdigest()
                        doc.doc_id = make_doc_id(final_url, doc.content_hash)
                    return self.verify_document_metadata(doc)

            if mime_type == "application/pdf":
                doc.retrieval_status = "EXTRACTING"
                doc.resolved_document_url = final_url
                doc.mime_type = "application/pdf"
                doc.raw_bytes = body
                doc.file_extension = ".pdf"
                doc.content_hash = hashlib.sha256(body).hexdigest()
                doc.doc_id = make_doc_id(final_url, doc.content_hash)
                try:
                    pdf_data = await asyncio.to_thread(self.extract_pdf_text, body, language=language)
                except Exception as exc:
                    doc.retrieval_status = "FAILED"
                    doc.processing_errors.append(f"PDF extraction error: {exc}")
                    doc.availability_message = f"PDF extraction failed: {exc}"
                    return self.verify_document_metadata(doc)

                doc.full_text = pdf_data["full_text"]
                doc.pages_text = pdf_data["pages_text"]
                doc.page_count = pdf_data["page_count"]
                doc.truncated = pdf_data["truncated"]
                doc.ocr_used = pdf_data["ocr_used"]
                doc.extraction_method = pdf_data["extraction_method"]
                doc.processing_errors.extend(pdf_data.get("errors") or [])
                doc.court = pdf_data.get("court") or ("Supreme Court of India" if "sci.gov.in" in doc.source_domain or "s3waas.gov.in" in final_url else None)
                doc.case_number = pdf_data.get("case_number")
                doc.citation = pdf_data.get("citation")
                doc.judgment_date = pdf_data.get("judgment_date")
                doc.bench = pdf_data.get("bench")
                doc.provisions = pdf_data.get("provisions", [])
                doc.language = pdf_data.get("language", "en")
                if (not doc.title or doc.title == clean_url) and pdf_data.get("title"):
                    doc.title = str(pdf_data["title"])[:500]
                return self.verify_document_metadata(doc)

            # Plain text fallback
            text = normalize_text(body.decode("utf-8", errors="replace"))
            doc.resolved_document_url = final_url
            doc.mime_type = mime_type
            doc.raw_bytes = body
            doc.file_extension = ".txt"
            doc.content_hash = hashlib.sha256(body).hexdigest()
            doc.doc_id = make_doc_id(final_url, doc.content_hash)
            doc.full_text = text
            doc.pages_text = [{"page_number": 1, "text": text, "method": "text"}] if text else []
            doc.page_count = 1 if text else 0
            doc.extraction_method = "plain_text"
            return self.verify_document_metadata(doc)

    # ------------------------------------------------------------------ Persistence & Indexing
    async def persist_document(
        self,
        db: AsyncSession,
        doc: ResolvedDocument,
        *,
        qdrant_store: Any = None,
        embedding_service: Any = None,
        keyword_search: Any = None,
    ) -> LibraryCatalogDocument:
        """Store original file, persist metadata/text to PostgreSQL, and index verified chunks into Qdrant + BM25."""
        # Deduplicate by content_hash or doc_id or original_url
        existing = None
        if doc.content_hash:
            existing = await db.scalar(
                select(LibraryCatalogDocument).where(
                    or_(
                        LibraryCatalogDocument.doc_id == doc.doc_id,
                        LibraryCatalogDocument.content_hash == doc.content_hash,
                    )
                )
            )
        if existing is None:
            existing = await db.scalar(
                select(LibraryCatalogDocument).where(
                    or_(
                        LibraryCatalogDocument.doc_id == doc.doc_id,
                        LibraryCatalogDocument.source_identifier == f"resolved:{doc.original_url}"[:255],
                    )
                )
            )

        if existing is not None:
            doc.doc_id = existing.doc_id
            if existing.storage_path and not doc.storage_path:
                doc.storage_path = existing.storage_path

        # Store raw file bytes (PDF/HTML) when retrieval succeeded or partially succeeded
        if doc.raw_bytes and not doc.storage_path and doc.retrieval_status in {"VERIFIED", "PARTIALLY_EXTRACTED"}:
            ext = doc.file_extension or (".pdf" if doc.mime_type == "application/pdf" else ".html")
            doc.storage_path = await asyncio.to_thread(
                store_resolved_document_bytes,
                doc.doc_id,
                ext,
                doc.raw_bytes,
                doc.mime_type or "application/octet-stream",
            )

        verif_map = {
            "OFFICIAL_PRIMARY": "VERIFIED_OFFICIAL",
            "AUTHORIZED_REPOSITORY": "VERIFIED_AUTHORIZED",
            "SECONDARY_SOURCE": "VERIFIED_REPUTABLE_SECONDARY",
            "UNVERIFIED": "UNVERIFIED",
        }
        completeness = (
            "COMPLETE_FULL_TEXT"
            if doc.retrieval_status == "VERIFIED"
            else ("PARTIAL_TEXT" if doc.retrieval_status == "PARTIALLY_EXTRACTED" else "METADATA_ONLY")
        )
        category = (
            "supreme_court"
            if (doc.court or "").lower().find("supreme court") >= 0 or "sci.gov.in" in doc.source_domain
            else ("bare_acts" if "indiacode" in doc.source_domain else "judgments")
        )

        record_values = {
            "doc_id": doc.doc_id,
            "title": (doc.title or doc.original_url)[:500],
            "category": category,
            "sub_category": doc.resource_kind.lower(),
            "court_or_authority": (doc.court or doc.source_domain or "External Legal Source")[:255],
            "citation_or_number": (doc.citation or doc.case_number or "")[:255] or None,
            "publication_date": doc.judgment_date[:50] if doc.judgment_date else None,
            "source_url": (doc.resolved_document_url or doc.original_url)[:1000],
            "source_identifier": f"resolved:{doc.original_url}"[:255],
            "language": doc.language[:20],
            "verification_status": verif_map.get(doc.source_classification, "UNVERIFIED"),
            "completeness_status": completeness,
            "content_hash": doc.content_hash,
            "case_number": doc.case_number[:255] if doc.case_number else None,
            "bench": doc.bench[:500] if doc.bench else None,
            "source_domain": doc.source_domain[:255] if doc.source_domain else None,
            "original_url": doc.original_url[:1000],
            "resolved_document_url": (doc.resolved_document_url or doc.original_url)[:1000],
            "source_classification": doc.source_classification,
            "retrieval_status": doc.retrieval_status,
            "mime_type": doc.mime_type[:100] if doc.mime_type else None,
            "storage_path": doc.storage_path[:1000] if doc.storage_path else None,
            "page_count": doc.page_count,
            "retrieval_timestamp": datetime.now(timezone.utc),
            "processing_errors": doc.processing_errors or None,
            "full_text": doc.full_text or None,
            "metadata_json": {
                "pages": doc.pages_text,
                "provisions": doc.provisions,
                "availability_message": doc.availability_message,
                "extraction_method": doc.extraction_method,
                "ocr_used": doc.ocr_used,
                "truncated": doc.truncated,
                "http_status": doc.http_status,
                "discovered_pdf_links": doc.discovered_pdf_links[:10],
            },
        }

        if existing is None:
            row = LibraryCatalogDocument(**record_values)
            db.add(row)
        else:
            row = existing
            for k, v in record_values.items():
                if k not in {"doc_id", "source_identifier"}:
                    setattr(row, k, v)

        await db.commit()
        await db.refresh(row)

        # Index only verified / partially extracted readable documents into Qdrant + BM25
        if (
            doc.retrieval_status in {"VERIFIED", "PARTIALLY_EXTRACTED"}
            and doc.full_text.strip()
            and (qdrant_store is not None or keyword_search is not None)
        ):
            await self._index_document_chunks(
                doc,
                qdrant_store=qdrant_store,
                embedding_service=embedding_service,
                keyword_search=keyword_search,
            )

        return row

    async def _index_document_chunks(
        self,
        doc: ResolvedDocument,
        *,
        qdrant_store: Any = None,
        embedding_service: Any = None,
        keyword_search: Any = None,
    ) -> int:
        """Index page-aware chunks into Qdrant and BM25 with full legal provenance."""
        page_chunks: list[tuple[int | None, str]] = []
        if doc.pages_text:
            for p in doc.pages_text:
                p_text = (p.get("text") or "").strip()
                pno = p.get("page_number")
                if not p_text:
                    continue
                for ch in chunk_text(p_text):
                    if ch.strip():
                        page_chunks.append((pno, ch.strip()))
        elif doc.full_text.strip():
            for ch in chunk_text(doc.full_text):
                if ch.strip():
                    page_chunks.append((None, ch.strip()))

        if not page_chunks:
            return 0

        # Cap per-document live indexing at 250 chunks to keep latency bounded; full text stays in PostgreSQL
        page_chunks = page_chunks[:250]
        doc_uuid = doc_id_to_qdrant_uuid(doc.doc_id)
        library_case_uuid = uuid.UUID("00000000-0000-0000-0000-000000000001")

        if keyword_search is not None:
            try:
                kw_payload = [
                    {
                        "chunk_id": str(doc_id_to_qdrant_uuid(doc.doc_id, f"c{idx}")),
                        "document_id": doc.doc_id,
                        "case_id": str(library_case_uuid),
                        "chunk_index": idx,
                        "page_number": pno,
                        "text": text,
                        "language": doc.language,
                        "document_type": doc.resource_kind,
                        "metadata": {
                            "library_doc_id": doc.doc_id,
                            "title": doc.title,
                            "court": doc.court,
                            "citation": doc.citation,
                            "original_url": doc.original_url,
                            "source_classification": doc.source_classification,
                            "retrieval_status": doc.retrieval_status,
                        },
                    }
                    for idx, (pno, text) in enumerate(page_chunks)
                ]
                keyword_search.index_chunks(kw_payload)
            except Exception as exc:
                logger.warning("BM25 indexing failed for %s: %s", doc.doc_id, exc)

        if qdrant_store is not None and embedding_service is not None:
            try:
                from backend.vectorstore.qdrant_service import upsert_chunks_batch

                await qdrant_store.initialize()
                vectors = await asyncio.to_thread(
                    embedding_service.embed_documents,
                    [text for _, text in page_chunks],
                )
                shared_meta = {
                    "library_doc_id": doc.doc_id,
                    "title": doc.title,
                    "court": doc.court,
                    "citation": doc.citation,
                    "judgment_date": doc.judgment_date,
                    "original_url": doc.original_url,
                    "resolved_document_url": doc.resolved_document_url,
                    "source_classification": doc.source_classification,
                    "retrieval_status": doc.retrieval_status,
                    "language": doc.language,
                    "document_type": doc.resource_kind,
                }
                await upsert_chunks_batch(
                    qdrant_store.client,
                    [
                        {
                            "chunk_id": doc_id_to_qdrant_uuid(doc.doc_id, f"c{idx}"),
                            "document_id": doc_uuid,
                            "case_id": library_case_uuid,
                            "chunk_index": idx,
                            "text": text,
                            "vector": vector,
                            "page_number": pno,
                            "metadata": shared_meta,
                            "model_name": embedding_service.model_name,
                        }
                        for idx, ((pno, text), vector) in enumerate(zip(page_chunks, vectors))
                    ],
                )
            except Exception as exc:
                logger.warning("Qdrant indexing failed for %s: %s", doc.doc_id, exc)

        return len(page_chunks)

    @staticmethod
    def create_document_reader_url(doc_id: str) -> str:
        return f"/api/v1/library/documents/{doc_id}"


document_resolution_service = DocumentResolutionService()
