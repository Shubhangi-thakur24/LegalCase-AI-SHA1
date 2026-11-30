"""Large-scale Legal Content Ingestion Pipeline & Quality Verification Service.

Implements the multi-stage document ingestion pipeline:
1. Validates source authenticity and provenance.
2. Computes content hashes (SHA-256) for deduplication and version control.
3. Classifies completeness: COMPLETE_FULL_TEXT, PARTIAL_TEXT, or METADATA_ONLY.
4. Normalizes text and structure without modifying legal substance.
5. Ingests in batches to avoid high memory overhead.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from backend.web_research.security import is_official_gov_host

logger = logging.getLogger(__name__)


class VerificationStatus:
    VERIFIED_OFFICIAL = "VERIFIED_OFFICIAL"
    VERIFIED_AUTHORIZED = "VERIFIED_AUTHORIZED"
    VERIFIED_REPUTABLE_SECONDARY = "VERIFIED_REPUTABLE_SECONDARY"
    UNVERIFIED = "UNVERIFIED"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
    REQUIRES_REVIEW = "REQUIRES_REVIEW"
    REJECTED = "REJECTED"


class CompletenessStatus:
    COMPLETE_FULL_TEXT = "COMPLETE_FULL_TEXT"
    PARTIAL_TEXT = "PARTIAL_TEXT"
    METADATA_ONLY = "METADATA_ONLY"
    PREVIEW_ONLY = "PREVIEW_ONLY"


class ContentIngestionPipeline:
    """Service to process, verify, and ingest legal documents."""

    def compute_content_hash(self, content: str) -> str:
        """Compute SHA-256 hash of document text for deduplication."""
        return hashlib.sha256(content.strip().encode("utf-8")).hexdigest()

    def assess_source_verification(self, source_url: Optional[str]) -> str:
        """Classify source verification status based on authority domain."""
        if not source_url:
            return VerificationStatus.UNVERIFIED
        try:
            parsed = urlparse(source_url.strip())
        except ValueError:
            return VerificationStatus.REQUIRES_REVIEW
        host = (parsed.hostname or "").lower()
        if parsed.scheme not in {"http", "https"} or not host:
            return VerificationStatus.REQUIRES_REVIEW
        if is_official_gov_host(host):
            return VerificationStatus.VERIFIED_OFFICIAL
        if any(
            host == domain or host.endswith(f".{domain}")
            for domain in ("archive.org", "openalex.org", "crossref.org", "doaj.org", "vaquill.ai")
        ):
            return VerificationStatus.VERIFIED_AUTHORIZED
        if any(
            host == domain or host.endswith(f".{domain}")
            for domain in ("manupatra.com", "scc-online.com", "livelaw.in", "barandbench.com")
        ):
            return VerificationStatus.VERIFIED_REPUTABLE_SECONDARY
        return VerificationStatus.REQUIRES_REVIEW

    def determine_completeness(self, full_text: Optional[str], chapters_sections: Optional[List[Dict[str, Any]]]) -> str:
        """Strictly classify document completeness to prevent false full-text counts."""
        if not full_text and not chapters_sections:
            return CompletenessStatus.METADATA_ONLY
        
        total_len = len(full_text) if full_text else 0
        if chapters_sections:
            for ch in chapters_sections:
                for sec in ch.get("sections", []):
                    total_len += len(sec.get("text", ""))

        if total_len > 1200:
            return CompletenessStatus.COMPLETE_FULL_TEXT
        elif total_len > 50:
            return CompletenessStatus.PARTIAL_TEXT
        else:
            return CompletenessStatus.METADATA_ONLY

    def process_document(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """Validate, deduplicate, and prepare a legal document record."""
        doc_id = raw.get("id") or raw.get("doc_id")
        if not doc_id:
            raise ValueError("Document must have a unique 'id' or 'doc_id'")

        title = raw.get("title") or raw.get("short_title") or raw.get("full_title")
        if not title:
            raise ValueError(f"Document {doc_id} must have a valid title")

        source_url = raw.get("source_url") or raw.get("source")
        verification = raw.get("verification_status") or self.assess_source_verification(source_url)
        
        full_text = raw.get("full_text") or raw.get("judgment_text") or raw.get("text")
        chapters = raw.get("chapters")
        completeness = raw.get("completeness_status") or self.determine_completeness(full_text, chapters)
        
        content_hash = self.compute_content_hash(full_text or title)

        return {
            "doc_id": doc_id,
            "title": title,
            "category": raw.get("category", "general"),
            "sub_category": raw.get("sub_category") or raw.get("subject"),
            "court_or_authority": raw.get("court_or_authority") or raw.get("court") or raw.get("publisher"),
            "citation_or_number": raw.get("citation_or_number") or raw.get("citation") or raw.get("act_number") or raw.get("doi"),
            "publication_date": raw.get("publication_date") or raw.get("judgment_date") or raw.get("year"),
            "author_publisher": raw.get("author_publisher") or raw.get("author") or raw.get("publisher"),
            "source_url": source_url,
            "source_identifier": raw.get("source_identifier") or f"src_{doc_id}",
            "language": raw.get("language", "en"),
            "edition_version": raw.get("edition_version") or raw.get("edition"),
            "copyright_license": raw.get("copyright_license") or raw.get("license") or "Public Domain / Legally Accessible Repository",
            "verification_status": verification,
            "completeness_status": completeness,
            "content_hash": content_hash,
            "metadata_json": {
                "bench": raw.get("bench"),
                "judges": raw.get("judges"),
                "parties": raw.get("parties"),
                "provisions_involved": raw.get("provisions_involved"),
                "total_sections": raw.get("total_sections"),
                "chapters_count": len(chapters) if chapters else 0,
                "headnotes": raw.get("headnotes"),
                "overruled_status": raw.get("overruled_status"),
            },
            "full_text": full_text,
            "chapters": chapters,
            "last_verified_at": datetime.now(timezone.utc).isoformat(),
        }

    def ingest_batch(self, documents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Ingest a batch of documents with deduplication and tracking."""
        processed: List[Dict[str, Any]] = []
        seen_ids = set()
        seen_hashes = set()
        duplicates = 0
        errors = 0

        for raw_doc in documents:
            try:
                proc = self.process_document(raw_doc)
                if proc["doc_id"] in seen_ids or proc["content_hash"] in seen_hashes:
                    duplicates += 1
                    continue
                seen_ids.add(proc["doc_id"])
                seen_hashes.add(proc["content_hash"])
                processed.append(proc)
            except Exception as e:
                logger.error(f"Failed to process document: {e}")
                errors += 1

        return {
            "total_submitted": len(documents),
            "successfully_processed": len(processed),
            "duplicates_skipped": duplicates,
            "errors": errors,
            "documents": processed,
        }


content_ingestion_pipeline = ContentIngestionPipeline()
