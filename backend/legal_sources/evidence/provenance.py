"""The provenance record that travels with imported material.

Every document the explorer brings into a case carries a record of
where it came from, what it was at the moment it was read, and what
may be done with it. The record is written into the chunk metadata, so
it reaches the vector store and the keyword index with the chunk, and
into the import ledger, so the case keeps a record even after the
search that produced it is long gone.

The record is deliberately explicit about the difference between the
authority that published the material and the service that served it.
A third-party provider's copy of an official document is not the same
thing as the official document, and the record says which one this is.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from backend.legal_sources.schemas import (
    LegalStatus,
    ProviderClass,
    SourceDescriptor,
    SourceDocumentDetail,
    SourceDocumentSummary,
)

IMPORT_CHANNEL = "legal_content_explorer"


import hashlib


def build_provenance(
    *,
    source: SourceDescriptor,
    document: SourceDocumentSummary | SourceDocumentDetail,
    retrieved_at: Optional[datetime] = None,
    content_sha256: Optional[str] = None,
    extra: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Return the provenance record for one document."""

    record: dict[str, Any] = {
        "import_channel": IMPORT_CHANNEL,
        "source_id": source.source_id,
        "source_display_name": source.display_name,
        "source_document_id": document.source_document_id,
        "provider_class": (
            document.provider_class.value
            if isinstance(document.provider_class, ProviderClass)
            else str(document.provider_class)
        ),
        "upstream_authority": document.upstream_authority
        or source.upstream_authority,
        "attribution": document.attribution or source.attribution,
        "source_type": document.source_type.value,
        "content_access": document.content_access.value,
        "title": document.title,
        "document_date": document.document_date,
        "case_reference": document.case_reference,
        "provision_reference": document.provision_reference,
        "source_url": document.source_url,
        "legal_status": document.legal_status.value,
        "legal_status_note": document.legal_status_note,
        "official_search_url": source.official_search_url_template,
        "retrieved_at": (
            retrieved_at or datetime.now(timezone.utc)
        ).isoformat(),
    }

    if content_sha256:
        record["content_sha256"] = content_sha256

    if extra:
        for key, value in extra.items():
            if value is not None:
                record[key] = value

    return record


def chunk_metadata(provenance: dict[str, Any]) -> dict[str, Any]:
    """Return the chunk metadata that carries the provenance.

    The values are kept short because they are written into every chunk
    of the document in the vector store.
    """

    meta = {
        "source_id": provenance.get("source_id"),
        "source_document_id": provenance.get("source_document_id"),
        "provider_class": provenance.get("provider_class"),
        "upstream_authority": provenance.get("upstream_authority"),
        "attribution": provenance.get("attribution"),
        "source_type": provenance.get("source_type"),
        "content_access": provenance.get("content_access"),
        "legal_status": provenance.get("legal_status"),
        "source_url": provenance.get("source_url"),
        "case_reference": provenance.get("case_reference"),
        "provision_reference": provenance.get("provision_reference"),
        "import_channel": provenance.get("import_channel"),
        "retrieved_at": provenance.get("retrieved_at"),
    }
    if provenance.get("content_sha256"):
        meta["content_sha256"] = provenance["content_sha256"]
    return meta


def verify_document_integrity(content: bytes, expected_sha256: str) -> bool:
    """Verify that document content matches its claimed cryptographic SHA-256 digest."""
    if not expected_sha256 or not content:
        return False
    digest = hashlib.sha256(content).hexdigest()
    return digest.lower() == expected_sha256.lower().strip()


def status_is_verified(status: LegalStatus) -> bool:
    """True only when a status rests on dated, authoritative evidence."""

    return status == LegalStatus.CURRENT_STATUS_VERIFIED


__all__ = [
    "IMPORT_CHANNEL",
    "build_provenance",
    "chunk_metadata",
    "status_is_verified",
    "verify_document_integrity",
]
