"""The import step: bringing a source document into a case.

The explorer never writes to the case library on its own. A reader
decides that a document belongs in a case, and this module carries that
decision out. The import reuses the document pipeline the application
already has: the same storage, the same validation, the same
extraction, the same chunking, the same embedding and the same index.
What is added is the provenance, which travels with the document into
every index it reaches.

The ledger is written before anything else happens and updated as each
step completes. That is what makes the state of an import honest: a
document that was found but never fetched says so, a document that was
fetched but never processed says so, and a document that reached the
vector store says so.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from uuid import UUID

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import Document, LegalSourceImport, User
from backend.documents.processing_service import process_stored_document
from backend.documents.storage import store_bytes
from backend.documents.validator import validate_document_file
from backend.legal_sources.adapters import get_adapter
from backend.legal_sources.evidence.provenance import (
    build_provenance,
    chunk_metadata,
)
from backend.legal_sources.schemas import (
    ImportState,
    ImportStatus,
    ImportStep,
)
from backend.knowledge_graph.schemas import (
    LegalDocumentInput,
    LegalSourceInput,
)

logger = logging.getLogger(__name__)

# The order the import goes through. The ledger records the step it
# reached, so the list has to be complete before the import starts.
IMPORT_SEQUENCE = (
    ImportState.METADATA_AVAILABLE,
    ImportState.SOURCE_DOCUMENT_AVAILABLE,
    ImportState.LOCALLY_IMPORTED,
    ImportState.TEXT_EXTRACTION_COMPLETE,
    ImportState.INDEXED_IN_VECTOR_SEARCH,
    ImportState.ADDED_TO_KNOWLEDGE_GRAPH,
)

# The states an import can end in without reaching the end of the
# sequence. They are recorded as a final step of their own.
FAILURE_SEQUENCE = (
    ImportState.IMPORT_FAILED,
    ImportState.IMPORT_RESTRICTED,
)

# The step that stands in for the extraction step when the document had
# to be read from an image.
EXTRACTION_STEP = ImportState.TEXT_EXTRACTION_COMPLETE
OCR_STEP = ImportState.OCR_REQUIRED


class ImportNotPermitted(Exception):
    """The source does not allow the material to be stored locally."""


class ImportFailed(Exception):
    """The import could not be completed."""


def _steps(
    state: ImportState,
    note: str = "",
    last_reached_state: Optional[ImportState] = None,
) -> list[dict[str, Any]]:
    """Return the steps an import has taken up to a given state.

    A failure is recorded as its own final step, so a reader can see
    how far the import got before it stopped.
    """

    steps: list[dict[str, Any]] = []
    now = datetime.now(timezone.utc).isoformat()

    active_state = last_reached_state or state
    target_idx = (
        IMPORT_SEQUENCE.index(active_state)
        if active_state in IMPORT_SEQUENCE
        else -1
    )

    for idx, candidate in enumerate(IMPORT_SEQUENCE):
        is_reached = idx <= target_idx
        steps.append(
            {
                "state": candidate.value,
                "reached": is_reached,
                "at": now if is_reached else None,
                "note": note if candidate == active_state else "",
            }
        )

    if state in FAILURE_SEQUENCE:
        steps.append(
            {
                "state": state.value,
                "reached": True,
                "at": now,
                "note": note,
            }
        )

    return steps


def _status_from_row(
    row: LegalSourceImport,
) -> ImportStatus:
    """Return the import status a ledger row stands for."""

    return ImportStatus(
        import_id=str(row.id),
        source_id=row.source_id,
        source_document_id=row.source_document_id,
        source_document_title=row.title or "",
        state=ImportState(row.state),
        steps=[ImportStep(**step) for step in (row.steps or [])],
        case_id=str(row.case_id),
        document_id=str(row.document_id) if row.document_id else None,
        checksum=row.checksum,
        provenance=dict(row.provenance or {}),
        warnings=list(row.warnings or []),
        error=row.error,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def import_source_document(
    *,
    source_id: str,
    source_document_id: str,
    case_id: UUID,
    user: User,
    db: AsyncSession,
    request: Request,
    title: Optional[str] = None,
    document_type: Optional[str] = None,
    note: Optional[str] = None,
) -> ImportStatus:
    """Bring one source document into one case and index it.

    The call is idempotent. A document that has already been imported
    into the case is not imported again, and the ledger that says so is
    returned.
    """

    from backend.legal_sources.settings import is_source_enabled

    if not await is_source_enabled(source_id, db):
        raise ImportNotPermitted(
            f"The source '{source_id}' is disabled by administrative policy."
        )

    adapter = get_adapter(source_id)

    if adapter is None:
        raise LookupError(f"The source '{source_id}' is not registered.")

    if not adapter.permits_import:
        raise ImportNotPermitted(
            f"The source '{source_id}' is reached by link. The explorer "
            "holds no copy of it, so it cannot be imported. Upload the "
            "document to the case instead."
        )

    existing = await db.scalar(
        select(LegalSourceImport).where(
            LegalSourceImport.case_id == case_id,
            LegalSourceImport.source_id == source_id,
            LegalSourceImport.source_document_id == source_document_id,
        )
    )

    if existing is not None and existing.document_id is not None:
        document = await db.scalar(
            select(Document).where(Document.id == existing.document_id)
        )

        if document is not None:
            return _status_from_row(existing)

    if existing is None:
        row = LegalSourceImport(
            case_id=case_id,
            imported_by=user.id,
            source_id=source_id,
            source_document_id=source_document_id,
            title=title or "",
            state=ImportState.METADATA_AVAILABLE.value,
            steps=_steps(ImportState.METADATA_AVAILABLE),
            warnings=[],
            provenance={},
        )
        db.add(row)
        await db.commit()
    else:
        row = existing
        row.error = None
        await db.commit()

    warnings: list[str] = []
    stored_path: Optional[Path] = None

    try:
        # ------------------------------------------------ describe the document
        detail = await adapter.get_document(source_document_id)

        provenance = build_provenance(
            source=adapter.descriptor,
            document=detail,
        )

        if note:
            provenance["import_note"] = note

        row.title = (title or detail.title or "")[:300]
        row.source_type = detail.source_type.value
        row.provider_class = detail.provider_class.value
        row.content_access = detail.content_access.value
        row.legal_status = detail.legal_status.value
        row.provenance = provenance
        row.state = ImportState.METADATA_AVAILABLE.value
        row.steps = _steps(ImportState.METADATA_AVAILABLE)
        await db.commit()

        # ------------------------------------------------ fetch the body
        fetched = await adapter.fetch_for_import(source_document_id)

        # Cryptographic provenance attestation: assert raw content hash
        computed_sha256 = hashlib.sha256(fetched.content).hexdigest()
        if fetched.checksum and fetched.checksum.lower() != computed_sha256.lower():
            raise ImportFailed(
                f"Cryptographic hash mismatch for {source_document_id}: "
                f"expected {fetched.checksum}, computed {computed_sha256}"
            )

        provenance["content_sha256"] = computed_sha256
        row.provenance = provenance
        row.checksum = computed_sha256

        row.state = ImportState.SOURCE_DOCUMENT_AVAILABLE.value
        row.steps = _steps(
            ImportState.SOURCE_DOCUMENT_AVAILABLE,
            f"Fetched {fetched.size_bytes} bytes from the source (SHA-256: {computed_sha256[:8]}...).",
        )
        await db.commit()

        # ------------------------------------------------ store it
        stored = await store_bytes(
            fetched.filename,
            fetched.content,
            content_type=fetched.content_type,
        )

        stored_path = stored.storage_path

        extension, size = validate_document_file(
            stored.storage_path,
            mime_type=fetched.content_type,
        )

        document = None

        if row.document_id is not None:
            document = await db.scalar(
                select(Document).where(Document.id == row.document_id)
            )

        if document is None:
            document = Document(
                case_id=case_id,
                uploaded_by=user.id,
                filename=stored.original_filename[:255],
                mime_type=fetched.content_type.split(";")[0][:100],
                file_size=size,
                storage_path=str(stored.storage_path),
                document_type=(
                    document_type or detail.source_type.value
                )[:50],
                status="UPLOADED",
            )
            db.add(document)
            await db.flush()

        row.document_id = document.id
        row.state = ImportState.LOCALLY_IMPORTED.value
        row.steps = _steps(
            ImportState.LOCALLY_IMPORTED,
            f"Stored as {extension} in the case library.",
        )
        await db.commit()

        # ------------------------------------------------ process it
        processed = await _process_document(
            document=document,
            db=db,
            request=request,
            provenance=provenance,
        )

        if processed.status == "REVIEW_REQUIRED":
            warnings.append(
                "The document was extracted but is marked for review, so "
                "the extracted text may not be complete."
            )

        row.state = ImportState.INDEXED_IN_VECTOR_SEARCH.value
        row.steps = _steps(
            ImportState.INDEXED_IN_VECTOR_SEARCH,
            "The document was extracted, chunked and indexed.",
        )
        await db.commit()

        # ------------------------------------------------ record the source
        graph_reached, graph_warning = await _record_source(
            document=document,
            case_id=case_id,
            source=adapter.descriptor,
            provenance=provenance,
        )

        if graph_reached:
            row.state = ImportState.ADDED_TO_KNOWLEDGE_GRAPH.value
            row.steps = _steps(
                ImportState.ADDED_TO_KNOWLEDGE_GRAPH,
                "The document was linked to its source in the graph.",
            )
        else:
            row.state = ImportState.INDEXED_IN_VECTOR_SEARCH.value
            row.steps = _steps(
                ImportState.INDEXED_IN_VECTOR_SEARCH,
                "The document was extracted, chunked and indexed.",
            )
            warnings.append(graph_warning)

        row.warnings = warnings
        await db.commit()
        await db.refresh(row)

        logger.info(
            "Legal source import completed",
            extra={
                "operation": "legal_source_import",
                "source_id": source_id,
                "source_document_id": source_document_id,
                "case_id": str(case_id),
                "document_id": str(document.id),
                "state": row.state,
            },
        )

        return _status_from_row(row)

    except ImportNotPermitted:
        await db.rollback()
        raise

    except Exception as exc:
        await db.rollback()

        if stored_path is not None and stored_path.exists():
            try:
                stored_path.unlink()
            except Exception:
                pass

        row = await db.scalar(
            select(LegalSourceImport).where(
                LegalSourceImport.case_id == case_id,
                LegalSourceImport.source_id == source_id,
                LegalSourceImport.source_document_id == source_document_id,
            )
        )

        if row is not None:
            last_state = (
                ImportState(row.state)
                if row.state in {s.value for s in IMPORT_SEQUENCE}
                else ImportState.METADATA_AVAILABLE
            )
            row.state = ImportState.IMPORT_FAILED.value
            row.steps = _steps(
                ImportState.IMPORT_FAILED,
                str(exc)[:400],
                last_reached_state=last_state,
            )
            row.error = str(exc)[:2000]
            row.warnings = warnings
            await db.commit()

        logger.exception(
            "Legal source import failed",
            extra={
                "operation": "legal_source_import",
                "source_id": source_id,
                "source_document_id": source_document_id,
                "case_id": str(case_id),
            },
        )

        raise ImportFailed(str(exc)) from exc


async def _process_document(
    *,
    document: Document,
    db: AsyncSession,
    request: Request,
    provenance: dict[str, Any],
) -> Document:
    """Run the document through the existing processing pipeline."""

    app_state = request.app.state

    return await process_stored_document(
        document_id=document.id,
        db=db,
        embedding_service=app_state.embedding_service,
        qdrant_store=app_state.qdrant_store,
        keyword_search=app_state.keyword_search,
        chunk_metadata=chunk_metadata(provenance),
    )


async def _record_source(
    *,
    document: Document,
    case_id: UUID,
    source: Any,
    provenance: Optional[dict[str, Any]] = None,
) -> tuple[bool, str]:
    """Link the document to its source in the knowledge graph.

    The graph is not required for an import to succeed. When it cannot
    be reached the import is still complete, and the reason is reported
    rather than swallowed.
    """

    try:
        from backend.knowledge_graph.services import KnowledgeGraphService

        service = KnowledgeGraphService()

        await service.index_document_source(
            LegalDocumentInput(
                document_id=str(document.id),
                case_id=str(case_id),
                filename=document.filename,
                language=document.language or "en",
                source_id=source.source_id,
                source_document_id=(provenance or {}).get(
                    "source_document_id"
                ),
                provider_class=source.provider_class.value,
                upstream_authority=source.upstream_authority,
                attribution=source.attribution,
                source_url=(provenance or {}).get("source_url"),
                legal_status=(provenance or {}).get("legal_status"),
                retrieved_at=(provenance or {}).get(
                    "retrieved_at"
                ) or datetime.now(timezone.utc).isoformat(),
            ),
            LegalSourceInput(
                source_id=source.source_id,
                display_name=source.display_name,
                provider_class=source.provider_class.value,
                upstream_authority=source.upstream_authority,
                attribution=source.attribution,
            ),
        )

        return True, ""

    except Exception as exc:  # noqa: BLE001 - the reason is reported
        logger.warning(
            "The knowledge graph did not accept the source record.",
            extra={"document_id": str(document.id)},
            exc_info=True,
        )

        return False, (
            "The document was imported, but the knowledge graph could not "
            f"record its source: {exc}"
        )


async def list_case_imports(
    *,
    case_id: UUID,
    db: AsyncSession,
) -> list[ImportStatus]:
    """Return the import ledger of one case."""

    rows = (
        await db.scalars(
            select(LegalSourceImport)
            .where(LegalSourceImport.case_id == case_id)
            .order_by(LegalSourceImport.created_at.desc())
        )
    ).all()

    return [_status_from_row(row) for row in rows]


__all__ = [
    "IMPORT_SEQUENCE",
    "ImportFailed",
    "ImportNotPermitted",
    "import_source_document",
    "list_case_imports",
]
