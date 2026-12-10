
"""API endpoints for legal document management and intelligence."""

import asyncio
import logging
import mimetypes
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.classification import (
    ClassificationAPIResponse,
    get_classification_service,
)
from backend.api.precedents import (
    PrecedentAPIResponse,
    PrecedentAPIResult,
    get_precedent_service,
)
from backend.core.case_permission import get_authorized_case
from backend.core.config import get_settings
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import Case, CaseAccess, Document, DocumentChunk, User
from backend.database.session import SessionLocal, get_db
from backend.documents.processing_service import process_stored_document
from backend.documents.storage import STORAGE_DIR, check_storage_containment, read_document_bytes, store_upload
from backend.documents.validator import validate_upload_file
from backend.agents.legal_entity.factory import get_pehchaan_service
from backend.ml.classification.inference.predictor import (
    ModelNotAvailableError as ClassificationModelNotAvailableError,
)
from backend.ml.classification.inference.remote_predictor import (
    RemoteInferenceError as ClassificationRemoteInferenceError,
    RemoteInferenceTimeoutError as ClassificationRemoteInferenceTimeoutError,
)
from backend.ml.classification.src.schemas import ClassificationRequest
from backend.ml.classification.src.service import ClassificationService
from backend.ml.precedents.inference.predictor import (
    ModelNotAvailableError as PrecedentModelNotAvailableError,
    RemoteInferenceError as PrecedentRemoteInferenceError,
    RemoteInferenceTimeoutError as PrecedentRemoteInferenceTimeoutError,
)
from backend.ml.precedents.src.schemas import PrecedentRequest
from backend.ml.precedents.src.service import PrecedentService
from backend.services.case_chat_factory import get_case_chat_service, prewarm_case_chat_service

logger = logging.getLogger(__name__)

_STATUS_FOR_CLIENT = {
    "UPLOADED": "queued",
    "PROCESSING": "processing",
    "PROCESSED": "processed",
    "REVIEW_REQUIRED": "needs_review",
    "FAILED": "failed",
}


def _document_payload(document: Document, *, include_text: bool = False) -> dict[str, Any]:
    metadata = document.processing_metadata or {}
    di = metadata.get("document_intelligence") or {}
    cls_info = di.get("classification") or {}
    payload: dict[str, Any] = {
        "id": str(document.id),
        "case_id": str(document.case_id),
        "name": document.filename,
        "type": document.doc_type,
        "language": document.ocr_language,
        "status": _STATUS_FOR_CLIENT.get(document.processing_status, "failed"),
        "pages": metadata.get("totalPages") or metadata.get("pageCount"),
        "size_bytes": document.file_size,
        "uploaded_at": document.created_at,
        "processed_at": document.updated_at if document.processing_status in {"PROCESSED", "REVIEW_REQUIRED", "FAILED"} else None,
        "tags": cls_info.get("legal_categories") or [],
        "ai_analysis": di.get("ai_analysis") or None,
        "precedents": di.get("precedents") or [],
        "statutory_crosswalks": di.get("statutory_crosswalks") or [],
        "metadata": metadata,
    }
    if include_text:
        payload["extracted_text"] = document.normalized_text
        payload["raw_text"] = document.raw_text
    return payload


def _entities_and_evidence_from_canonical(document: Document) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    metadata = document.processing_metadata or {}
    di = metadata.get("document_intelligence") or {}
    canonical = di.get("canonical_document") or {}
    legal_ner = di.get("legal_ner") or {}
    classification = di.get("classification") or {}

    entities: list[dict[str, Any]] = []
    for entity in legal_ner.get("entities", []):
        if not isinstance(entity, dict):
            continue
        source_text = entity.get("source_text")
        if not source_text:
            continue
        etype = entity.get("entity_type") or "other"
        eid = str(document.id) + ":" + etype + ":" + source_text[:40]
        entities.append(
            {
                "id": eid,
                "type": etype,
                "value": source_text,
                "page": entity.get("page_number"),
                "block_id": entity.get("block_id"),
                "normalized_value": entity.get("normalized_value"),
                "language": entity.get("language"),
                "confidence": entity.get("confidence"),
                "evidence_text": entity.get("evidence_text"),
                "bbox": entity.get("bbox"),
            }
        )

    evidence: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entity in legal_ner.get("entities", []):
        if not isinstance(entity, dict):
            continue
        excerpt = entity.get("evidence_text") or entity.get("source_text")
        if not excerpt:
            continue
        key = str(entity.get("page_number")) + ":" + excerpt[:80]
        if key in seen:
            continue
        seen.add(key)
        etype = entity.get("entity_type") or "other"
        source = entity.get("source") or "layout_aware_extraction"
        evidence.append(
            {
                "id": "ev-" + str(document.id) + ":" + key,
                "label": etype,
                "documentName": document.filename,
                "page": entity.get("page_number"),
                "excerpt": excerpt,
                "retrievalMethod": source,
            }
        )

    for span in classification.get("evidence_spans", []):
        if span and span not in seen:
            seen.add(span)
            evidence.append(
                {
                    "id": "ev-cls-" + str(document.id) + ":" + span[:40],
                    "label": "classification evidence",
                    "documentName": document.filename,
                    "page": None,
                    "excerpt": span,
                    "retrievalMethod": "llm_classification",
                }
            )

    return entities, evidence


def _canonical_document_payload(document: Document) -> dict[str, Any]:
    metadata = document.processing_metadata or {}
    di = metadata.get("document_intelligence") or {}
    canonical = di.get("canonical_document") or {}
    if not canonical:
        return {}
    return {
        "schema_version": canonical.get("schema_version"),
        "document_id": canonical.get("document_id"),
        "source": canonical.get("source"),
        "document_metadata": canonical.get("document_metadata"),
        "pages": canonical.get("pages"),
        "tables": canonical.get("tables"),
        "extraction_warnings": canonical.get("extraction_warnings"),
        "stages": di.get("stages"),
        "overall_status": di.get("overall_status"),
        "total_duration_ms": di.get("total_duration_ms"),
        "legal_ner": di.get("legal_ner"),
        "classification": di.get("classification"),
        "roi_crops": di.get("roi_crops"),
        "colpali_embeddings": di.get("colpali_embeddings"),
    }


router = APIRouter(
    prefix="/api/v1/cases",
    tags=["Documents"],
)




class DocumentPrecedentRequest(BaseModel):
    """Optional settings for retrieving precedents related to a document."""

    model_config = ConfigDict(extra="forbid")

    query: str | None = Field(
        default=None,
        min_length=1,
        max_length=10_000,
    )
    language: str | None = Field(
        default=None,
        max_length=20,
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Research query must not be empty.")
        return value

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Language must not be empty when provided.")
        return value


@router.get("/{case_id}/documents")
@limiter.limit("30/minute")
async def list_case_documents(
    request: Request,
    case_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    """List documents only after checking access to their case."""
    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    documents = await db.scalars(
        select(Document)
        .where(Document.case_id == case_id)
        .order_by(Document.created_at.desc())
    )
    return [_document_payload(document) for document in documents.all()]


@router.get("/{case_id}/documents/{document_id}")
@limiter.limit("30/minute")
async def get_case_document(
    request: Request,
    case_id: UUID,
    document_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Return extracted text and exact stored passage page references."""
    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    document = await db.scalar(
        select(Document).where(Document.id == document_id, Document.case_id == case_id)
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found in this case.")

    chunks = await db.scalars(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.page_number, DocumentChunk.chunk_index)
    )
    page_text: dict[int, list[str]] = {}
    for chunk in chunks.all():
        if chunk.page_number is not None:
            page_text.setdefault(chunk.page_number, []).append(chunk.text)
    page_references = {
        page.get("pageNumber")
        for page in (document.processing_metadata or {}).get("pages", [])
        if isinstance(page, dict) and isinstance(page.get("pageNumber"), int)
    }
    page_references.update(page_text)
    payload = _document_payload(document, include_text=True)
    payload["pages_text"] = [
        {"page": page, "text": "\n".join(page_text.get(page, []))}
        for page in sorted(page_references)
    ]
    entities, evidence = _entities_and_evidence_from_canonical(document)
    payload["entities"] = entities
    payload["evidence"] = evidence
    return payload


@router.get("/{case_id}/documents/{document_id}/view")
@limiter.limit("30/minute")
async def get_case_document_view_url(
    request: Request,
    case_id: UUID,
    document_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Return the authenticated inline file URL for a case document."""
    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    document = await db.scalar(
        select(Document).where(Document.id == document_id, Document.case_id == case_id)
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found in this case.")
    return {"view_url": f"/api/v1/cases/{case_id}/documents/{document_id}/file"}


@router.get("/{case_id}/documents/{document_id}/file")
@limiter.limit("30/minute")
async def stream_case_document_file(
    request: Request,
    case_id: UUID,
    document_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Stream the original uploaded or imported file for an authorized case document."""
    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    document = await db.scalar(
        select(Document).where(Document.id == document_id, Document.case_id == case_id)
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found in this case.")

    raw_path = getattr(document, "storage_path", None)
    if not raw_path:
        raise HTTPException(status_code=404, detail="Original file path is unavailable.")
    try:
        file_path = check_storage_containment(raw_path, STORAGE_DIR)
    except ValueError:
        raise HTTPException(status_code=404, detail="Original file not found on storage.") from None
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Original file not found on storage.")

    media_type, _ = mimetypes.guess_type(document.filename or file_path.name)
    return Response(
        content=read_document_bytes(raw_path),
        media_type=media_type or "application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{document.filename or file_path.name}"'},
    )


@router.get(
    "/{case_id}/documents/{document_id}/canonical",
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def get_case_document_canonical(
    request: Request,
    case_id: UUID,
    document_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )
    document = await db.scalar(
        select(Document).where(Document.id == document_id, Document.case_id == case_id)
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found in this case.")
    payload = _canonical_document_payload(document)
    if not payload:
        raise HTTPException(
            status_code=404,
            detail="Canonical document is not available for this document.",
        )
    return payload






def _classification_service() -> Any:
    """Return the classification service, or nothing when it is not usable."""

    try:
        return get_classification_service()
    except Exception:  # noqa: BLE001 - the document is still processed
        logger.warning("The classification agent is not available.")
        return None


def _entity_service() -> Any:
    """Return the entity service, or nothing when it is not usable."""

    try:
        return get_pehchaan_service()
    except Exception:  # noqa: BLE001 - the document is still processed
        logger.warning("The entity agent is not available.")
        return None


async def _resolve_indexing_services(app_state: Any, request: Request | None = None) -> tuple[Any, Any, Any]:
    """Return (embedding_service, qdrant_store, keyword_search), or (None, None, None) if RAG is unavailable."""
    try:
        if request is not None:
            await get_case_chat_service(request)
        else:
            await prewarm_case_chat_service(app_state)
    except Exception as exc:  # noqa: BLE001 - PostgreSQL + DI pipeline still succeeds without Qdrant
        logger.warning(
            "Vector/keyword indexing unavailable during document processing (%s); continuing in PostgreSQL mode.",
            exc,
        )
        return None, None, None

    embedding_service = getattr(app_state, "embedding_service", None)
    qdrant_store = getattr(app_state, "qdrant_store", None)
    keyword_search = getattr(app_state, "keyword_search", None)
    if not all((embedding_service, qdrant_store, keyword_search)):
        return None, None, None
    return embedding_service, qdrant_store, keyword_search


async def _run_document_pipeline(
    *,
    case_id: UUID,
    document_id: UUID,
    db: AsyncSession,
    app_state: Any,
    request: Request | None = None,
) -> Document:
    """Run extraction, DI analysis, DB chunking, optional vector indexing, and graph update."""
    embedding_service, qdrant_store, keyword_search = await _resolve_indexing_services(
        app_state, request=request
    )
    processed_document = await process_stored_document(
        document_id=document_id,
        db=db,
        embedding_service=embedding_service,
        qdrant_store=qdrant_store,
        keyword_search=keyword_search,
        classification_service=_classification_service(),
        entity_service=_entity_service(),
    )
    try:
        from backend.knowledge_graph.incremental_updater import get_incremental_updater
        case_obj = await db.scalar(select(Case).where(Case.id == case_id))
        case_title = case_obj.title if case_obj else f"Case {case_id}"
        case_sec = getattr(case_obj, "security_level", "PRIVATE")
        doc_text = processed_document.normalized_text or ""
        await get_incremental_updater().update_from_document(
            document_id=str(document_id),
            case_id=str(case_id),
            case_title=case_title,
            text=doc_text,
            security_level=case_sec,
            language=processed_document.ocr_language or "en",
        )
    except Exception as kg_exc:
        logger.warning("Incremental graph update non-fatal notice: %s", kg_exc)
    return processed_document


def _schedule_queued_fallback(case_id: UUID, document_id: UUID, app_state: Any) -> None:
    """Schedule an automatic fallback processor if client upload does not trigger /process within 3s."""
    if getattr(get_settings(), "environment", "") == "testing":
        return

    async def _fallback() -> None:
        await asyncio.sleep(3.0)
        try:
            async with SessionLocal() as bg_db:
                doc = await bg_db.scalar(
                    select(Document).where(Document.id == document_id, Document.case_id == case_id)
                )
                if doc is None or doc.status != "UPLOADED":
                    return
                await _run_document_pipeline(
                    case_id=case_id,
                    document_id=document_id,
                    db=bg_db,
                    app_state=app_state,
                )
        except Exception as exc:  # noqa: BLE001 - background fallback must never crash event loop
            logger.warning("Background fallback processing ended for document %s: %s", document_id, exc)

    try:
        asyncio.create_task(_fallback())
    except RuntimeError:
        pass

@router.post(
    "/{case_id}/documents",
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
async def upload_document(
    request: Request,
    case_id: UUID,
    file: UploadFile = File(...),
    source_url: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Upload a document to a case owned by or shared with the user."""

    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )

    if source_url:
        parsed_source = urlsplit(source_url)
        if (
            len(source_url) > 2048
            or parsed_source.scheme != "https"
            or parsed_source.hostname not in {
                "api.sci.gov.in", "cdnbbsr.s3waas.gov.in", "scr.sci.gov.in",
                "www.indiacode.nic.in", "indiacode.nic.in", "www.legislative.gov.in",
            }
        ):
            raise HTTPException(status_code=422, detail="Source URL must use a verified official legal source.")

    stored = await store_upload(file)

    existing_document = await db.scalar(
        select(Document).where(
            Document.case_id == case_id,
            Document.filename == stored.original_filename[:255],
        )
    )
    if existing_document is not None:
        Path(stored.storage_path).unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A document with this name already exists in this case. Rename the file or remove the existing one before uploading again.",
        )

    document = Document(
        case_id=case_id,
        uploaded_by=user.id,
        filename=stored.original_filename[:255],
        mime_type=stored.content_type[:100],
        file_size=stored.size_bytes,
        storage_path=str(stored.storage_path),
        status="UPLOADED",
        processing_metadata={"source_url": source_url} if source_url else None,
    )

    try:
        db.add(document)
        await db.commit()
        await db.refresh(document)

    except Exception:
        await db.rollback()
        Path(stored.storage_path).unlink(missing_ok=True)
        raise

    _schedule_queued_fallback(case_id, document.id, request.app.state)
    return _document_payload(document)


@router.post("/{case_id}/documents/batch", status_code=status.HTTP_200_OK)
@limiter.limit("5/minute")
async def upload_document_batch(
    request: Request,
    case_id: UUID,
    files: list[UploadFile] = File(...),
    batch_id: UUID = Form(...),
    intake_kinds: list[str] = Form(default=[]),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Accept an ordered, idempotently retryable batch of case documents."""
    await get_authorized_case(case_id=case_id, user=user, db=db, allowed_roles={"EDITOR"})
    if not files:
        raise HTTPException(status_code=400, detail="Select at least one document or image.")
    if len(files) > 10:
        for file in files:
            await file.close()
        raise HTTPException(status_code=413, detail="A submission can contain at most 10 files.")
    allowed_kinds = {"document_upload", "image_upload", "camera_capture"}
    if len(intake_kinds) != len(files) or any(kind not in allowed_kinds for kind in intake_kinds):
        for file in files:
            await file.close()
        raise HTTPException(status_code=422, detail="Unsupported intake type.")

    existing_result = await db.scalars(
        select(Document).where(
            Document.case_id == case_id,
            Document.uploaded_by == user.id,
            Document.processing_metadata["intakeMetadata"]["batchId"].as_string() == str(batch_id),
        )
    )
    existing_by_order = {
        (document.processing_metadata or {}).get("intakeMetadata", {}).get("order"): document
        for document in existing_result.all()
    }
    max_batch_bytes = 50 * 1024 * 1024
    total_bytes = sum(document.file_size for document in existing_by_order.values())
    items: list[dict[str, Any]] = []
    for order, file in enumerate(files):
        prior = existing_by_order.get(order)
        if prior is not None:
            items.append({"order": order, "filename": prior.filename, "existing": True, "document": _document_payload(prior)})
            await file.close()
            continue
        try:
            intake_kind = intake_kinds[order]
            extension, size = await validate_upload_file(file)
            if total_bytes + size > max_batch_bytes:
                raise HTTPException(status_code=413, detail="The combined file size exceeds the 50 MB submission limit.")
            total_bytes += size
            stored = await store_upload(file, validated_info=(extension, size))
            intake_metadata = {"batchId": str(batch_id), "order": order, "kind": intake_kind}
            document = Document(
                case_id=case_id,
                uploaded_by=user.id,
                filename=stored.original_filename[:255],
                mime_type=stored.content_type[:100],
                file_size=stored.size_bytes,
                storage_path=str(stored.storage_path),
                status="UPLOADED",
                processing_metadata={"processingStatus": "queued", "intakeMetadata": intake_metadata},
            )
            try:
                db.add(document)
                await db.commit()
                await db.refresh(document)
            except Exception:
                await db.rollback()
                Path(stored.storage_path).unlink(missing_ok=True)
                raise
            _schedule_queued_fallback(case_id, document.id, request.app.state)
            items.append({"order": order, "filename": document.filename, "existing": False, "document": _document_payload(document)})
        except HTTPException as exc:
            items.append({"order": order, "filename": (file.filename or "document")[:255], "error": exc.detail})
        except Exception:
            logger.exception("A file in a case intake batch could not be stored.")
            items.append({"order": order, "filename": (file.filename or "document")[:255], "error": "This file could not be stored. Retry it or choose a different file."})
        finally:
            await file.close()

    successes = sum(1 for item in items if "document" in item)
    failures = len(items) - successes
    return {
        "batch_id": str(batch_id),
        "items": items,
        "success_count": successes,
        "failure_count": failures,
        "partial_success": successes > 0 and failures > 0,
    }



@router.post(
    "/{case_id}/documents/{document_id}/process",
    status_code=status.HTTP_200_OK,
)
@limiter.limit("30/minute")
async def process_document_endpoint(
    request: Request,
    case_id: UUID,
    document_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Extract and normalize text from an uploaded legal document."""

    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )

    document = await db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.case_id == case_id,
        )
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found in this case.",
        )

    if document.status == "PROCESSING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This document is already being processed. Please wait for it to finish.",
        )

    try:
        processed_document = await _run_document_pipeline(
            case_id=case_id,
            document_id=document_id,
            db=db,
            app_state=request.app.state,
            request=request,
        )
    except HTTPException:
        # Preserve intentional HTTP errors raised by the service factory.
        raise

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The stored document file is missing.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "The document could not be processed. "
                "Check its format and contents."
            ),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Document processing failed.",
        ) from exc

    return _document_payload(processed_document)



@router.post(
    "/{case_id}/documents/{document_id}/classify",
    response_model=ClassificationAPIResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def classify_stored_document(
    request: Request,
    case_id: UUID,
    document_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    service: ClassificationService = Depends(get_classification_service),
) -> ClassificationAPIResponse:
    """Classify an extracted legal document using remote inference."""

    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )

    document = await db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.case_id == case_id,
        )
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found in this case.",
        )

    if document.processing_status not in {"PROCESSED", "REVIEW_REQUIRED"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Process the document before classification.",
        )

    text = document.normalized_text

    if not text or not text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The document has no extracted text to classify.",
        )

    classification_request = ClassificationRequest(
        text=text,
        filename=document.filename,
        language=document.ocr_language,
    )

    try:
        result = await asyncio.to_thread(service.classify, classification_request)

    except ClassificationModelNotAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Classification inference is currently unavailable.",
        ) from exc

    except ClassificationRemoteInferenceTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The remote classification provider timed out.",
        ) from exc

    except ClassificationRemoteInferenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The remote classification provider failed.",
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Document classification failed.",
        ) from exc

    return ClassificationAPIResponse(
        label=result.label,
        tags=[t.strip() for t in (result.explanation or "").split(";") if t.strip()],
        detected_language=document.ocr_language,
        confidence=result.confidence,
        model_version=result.model_version,
        needs_review=result.needs_review,
        explanation=result.explanation,
    )




@router.post(
    "/{case_id}/documents/{document_id}/precedents",
    response_model=PrecedentAPIResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute")
async def retrieve_document_precedents(
    request: Request,
    case_id: UUID,
    document_id: UUID,
    payload: DocumentPrecedentRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    service: PrecedentService = Depends(get_precedent_service),
) -> PrecedentAPIResponse:
    """Retrieve legal precedents related to a processed legal document."""

    # Permit users who own the case or have an authorized viewing/editing role.
    await get_authorized_case(
        case_id=case_id,
        user=user,
        db=db,
        allowed_roles={"VIEWER", "EDITOR"},
    )

    # Restrict document lookup to the specified case.
    document = await db.scalar(
        select(Document).where(
            Document.id == document_id,
            Document.case_id == case_id,
        )
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found in this case.",
        )

    # Precedent retrieval requires a successfully processed document.
    processing_status = getattr(
        document,
        "processing_status",
        getattr(document, "status", None),
    )
    if processing_status not in {"PROCESSED", "REVIEW_REQUIRED"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Process the document before retrieving precedents.",
        )

    text = document.normalized_text

    if not text or not text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The document has no extracted text for precedent retrieval.",
        )

    # Use the supplied research query, or fall back to document text.
    query = (
        payload.query
        if payload.query is not None
        else text.strip()[:10_000]
    )

    language = payload.language or getattr(
        document,
        "ocr_language",
        getattr(document, "language", None),
    )

    precedent_request = PrecedentRequest(
        query=query,
        language=language,
        top_k=payload.top_k,
    )

    try:
        result = await asyncio.to_thread(service.retrieve, precedent_request)

    except PrecedentModelNotAvailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Precedent retrieval is currently unavailable.",
        ) from exc

    except PrecedentRemoteInferenceTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The remote precedent provider timed out.",
        ) from exc

    except PrecedentRemoteInferenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The remote precedent provider failed.",
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Legal precedent retrieval failed.",
        ) from exc

    return PrecedentAPIResponse(
        results=[
            PrecedentAPIResult(
                case_id=item.case_id,
                title=item.title,
                relevance_score=item.relevance_score,
                citation=item.citation,
                source_url=item.source_url,
                supporting_text=item.supporting_text,
            )
            for item in result.results
        ],
        model_name=result.model_name,
        model_version=result.model_version,
    )


documents_root_router = APIRouter(
    prefix="/api/v1/documents",
    tags=["Documents"],
)

_STATUS_FROM_CLIENT = {
    "queued": "UPLOADED",
    "processing": "PROCESSING",
    "processed": "PROCESSED",
    "needs_review": "REVIEW_REQUIRED",
    "failed": "FAILED",
}


@documents_root_router.get("")
@limiter.limit("30/minute")
async def list_documents_across_cases(
    request: Request,
    page_size: int = 50,
    status: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    """List documents across all cases accessible by the authenticated user."""
    accessible_cases = select(Case.id).where(
        or_(
            Case.owner_id == user.id,
            Case.security_level == "PUBLIC",
            and_(
                Case.id.in_(
                    select(CaseAccess.case_id).where(
                        CaseAccess.user_id == user.id,
                        CaseAccess.revoked_at.is_(None),
                    )
                ),
                Case.security_level != "PRIVATE",
            ),
        )
    )
    stmt = (
        select(Document)
        .where(Document.case_id.in_(accessible_cases))
        .order_by(Document.created_at.desc())
        .limit(min(max(page_size, 1), 100))
    )
    if status:
        tokens = [s.strip() for s in status.split(",") if s.strip()]
        db_statuses = [
            _STATUS_FROM_CLIENT.get(s.lower(), s.upper())
            for s in tokens
        ]
        if db_statuses:
            stmt = stmt.where(Document.processing_status.in_(db_statuses))

    documents = await db.scalars(stmt)
    return [_document_payload(document) for document in documents.all()]
