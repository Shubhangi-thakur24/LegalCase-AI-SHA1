import asyncio
import logging
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.database.models import Document, DocumentChunk
from backend.documents.chunker import chunk_text
from backend.documents.processor import process_document
from backend.document_intelligence.schemas import (
    DocExtractionRequest,
    Language,
    ProcessingStatus,
)
from backend.agents.adapters.ingestion_agents import run_ingestion_agents
from backend.document_intelligence.service import build_processing_metadata

logger = logging.getLogger(__name__)

_DOCUMENT_STATUS_BY_RESULT = {
    ProcessingStatus.COMPLETED: "PROCESSED",
    ProcessingStatus.PARTIAL: "REVIEW_REQUIRED",
    ProcessingStatus.LOW_QUALITY: "REVIEW_REQUIRED",
    ProcessingStatus.FAILED: "FAILED",
}


async def _remove_external_indexes(
    document_id: UUID,
    qdrant_store: Any,
    keyword_search: Any,
) -> None:
    """Remove all indexed chunks belonging to a document.

    Each index is cleaned independently so that a failure in one does
    not prevent the other from being attempted. Failures are logged with
    the document id and re-raised so callers can decide how to handle
    them, but the function never silently swallows an error.
    """
    errors: list[Exception] = []

    if qdrant_store is not None:
        try:
            await qdrant_store.delete_document(document_id)
        except Exception as exc:  # noqa: BLE001 - reported to caller
            logger.exception(
                "Failed to remove Qdrant chunks for document",
                extra={"document_id": str(document_id)},
            )
            errors.append(exc)

    if keyword_search is not None:
        try:
            keyword_search.remove_document(str(document_id))
        except Exception as exc:  # noqa: BLE001 - reported to caller
            logger.exception(
                "Failed to remove BM25 chunks for document",
                extra={"document_id": str(document_id)},
            )
            errors.append(exc)

    if errors:
        raise RuntimeError(
            f"Failed to remove external indexes for document {document_id}."
        ) from errors[0]


async def _generate_embeddings(
    texts: list[str],
    embedding_service: Any,
) -> list[Any]:
    """Generate embeddings without blocking the async event loop."""

    if not texts:
        return []

    vectors = await asyncio.to_thread(
        embedding_service.embed_documents,
        texts,
    )

    if len(vectors) != len(texts):
        raise RuntimeError(
            "Embedding count does not match the number of document chunks."
        )

    expected_dimension = embedding_service.dimension

    for index, vector in enumerate(vectors):
        if len(vector) != expected_dimension:
            raise RuntimeError(
                f"Embedding dimension mismatch for chunk {index}: "
                f"expected {expected_dimension}, got {len(vector)}."
            )

    return vectors


def _build_keyword_chunks(
    document: Document,
    chunks: list[DocumentChunk],
) -> list[dict[str, Any]]:
    """Build the payload expected by the BM25 keyword index."""
    keyword_chunks = []

    for chunk in chunks:
        metadata = chunk.metadata_ or {}

        keyword_chunks.append(
            {
                "chunk_id": str(chunk.id),
                "document_id": str(document.id),
                "case_id": str(document.case_id),
                "chunk_index": chunk.chunk_index,
                "page_number": chunk.page_number,
                "text": chunk.text,
                "language": document.language,
                "document_type": document.document_type,
                "metadata": metadata,
            }
        )

    return keyword_chunks


async def _upsert_qdrant_chunks(
    document: Document,
    chunks: list[DocumentChunk],
    vectors: list[Any],
    embedding_service: Any,
    qdrant_store: Any,
) -> None:
    """Write document chunks and their vectors to Qdrant."""
    await qdrant_store.initialize()

    for chunk, vector in zip(chunks, vectors):
        metadata = chunk.metadata_ or {}

        await qdrant_store.add_chunk(
            chunk_id=chunk.id,
            document_id=document.id,
            case_id=document.case_id,
            chunk_index=chunk.chunk_index,
            text=chunk.text,
            vector=vector,
            page_number=chunk.page_number,
            metadata={
                **metadata,
                "language": document.language,
                "document_type": document.document_type,
            },
            model_name=embedding_service.model_name,
        )


def _page_aware_chunks(
    pages: list[Any],
    text: str,
) -> list[tuple[int | None, str]]:
    """Split the document into chunks and keep the page each came from.

    A document without pages, such as a plain text file, is split as a
    whole and its chunks carry no page number. Duplicate chunks within
    the document are filtered to prevent index bloat and skewed retrieval.
    """

    chunks: list[tuple[int | None, str]] = []
    seen: set[str] = set()

    if pages:
        for page in pages:
            p_text = (getattr(page, "text", "") or getattr(page, "source_text", "") or "").strip()
            if p_text:
                for page_chunk in chunk_text(p_text):
                    normalized = page_chunk.strip().lower()
                    if normalized and normalized not in seen:
                        seen.add(normalized)
                        chunks.append((page.page_number, page_chunk))

        if chunks:
            return chunks

    for document_chunk in chunk_text(text):
        normalized = document_chunk.strip().lower()
        if normalized and normalized not in seen:
            seen.add(normalized)
            chunks.append((None, document_chunk))

    return chunks


async def process_stored_document(
    document_id: UUID,
    db: AsyncSession,
    *,
    embedding_service: Any = None,
    qdrant_store: Any = None,
    keyword_search: Any = None,
    doc_agent: Any = None,
    classification_service: Any = None,
    entity_service: Any = None,
    chunk_metadata: dict[str, Any] | None = None,
    document_intelligence_orchestrator: Any = None,
    bilingual_translator: Any = None,
    llm_client: Any = None,
) -> Document:
    """
    Extract and process a stored document.

    Processing pipeline:
        1. Load and validate the stored document.
        2. Read the document with the document intelligence agent.
        3. Detect its language.
        4. Split the text into chunks that keep their page.
        5. Persist extracted text and chunks in PostgreSQL.
        6. Generate embeddings and index chunks in Qdrant.
        7. Index chunks in BM25 for keyword retrieval.
        8. Hand the extracted text to the classification and the entity
           agent, when they are available.
        9. Update the document processing status.

    The three indexing services are optional, but must be supplied
    together. If omitted, processing retains PostgreSQL-only behavior.

    ``chunk_metadata`` is merged into the metadata of every chunk. The
    legal content explorer uses it to record where a document came
    from, so the provenance travels with the chunk into the vector
    store and the keyword index without a second pipeline.
    """
    from backend.agents.document_intelligence.agent import DocAgent

    document = await db.scalar(
        select(Document).where(Document.id == document_id)
    )

    if document is None:
        raise ValueError("Document not found")

    from backend.documents.storage import (
        STORAGE_DIR, check_storage_containment, cleanup_decrypted_path,
        get_document_local_path,
    )
    storage_path = get_document_local_path(document.storage_path).resolve()

    if not storage_path.is_file():
        document.status = "FAILED"
        await db.commit()
        raise FileNotFoundError("Stored document file not found")

    check_storage_containment(storage_path, STORAGE_DIR)

    services = (
        embedding_service,
        qdrant_store,
        keyword_search,
    )

    if any(service is not None for service in services) and not all(
        service is not None for service in services
    ):
        cleanup_decrypted_path(storage_path)
        raise ValueError(
            "embedding_service, qdrant_store, and keyword_search "
            "must either all be provided or all be omitted."
        )

    indexing_enabled = all(service is not None for service in services)

    existing_meta = dict(document.processing_metadata or {})
    intake_metadata = existing_meta.get("intakeMetadata")
    retry_count = existing_meta.get("retryCount", 0)
    if document.status in {"FAILED", "REVIEW_REQUIRED"}:
        retry_count += 1

    document.status = "PROCESSING"
    document.processing_metadata = {
        **existing_meta,
        "processingStatus": "processing",
        "processingStage": "extracting",
        "retryCount": retry_count,
        **({"intakeMetadata": intake_metadata} if isinstance(intake_metadata, dict) else {}),
    }
    try:
        if doc_agent is None:
            doc_agent = DocAgent()
        await db.commit()
        extraction_request = DocExtractionRequest(
            document_id=str(document.id),
            storage_path=str(storage_path),
            filename=document.filename,
            mime_type=document.mime_type,
            file_size=document.file_size,
            max_pages=get_settings().max_document_pages,
        )

        result = await asyncio.to_thread(
            doc_agent.extract,
            extraction_request,
        )

        # Layout-aware bilingual document intelligence (additive, optional).
        # Runs the orchestrator over the already-extracted result and merges
        # canonical JSON, stage tracking, NER, classification, ROI crops and
        # ColPali embeddings into the processing metadata. Failures here are
        # warnings only and never break the existing extraction flow.
        orchestration_result = None
        try:
            from backend.document_intelligence.orchestrator import (
                DocumentIntelligenceOrchestrator,
            )
            orchestrator = DocumentIntelligenceOrchestrator()
            orchestration_result = await asyncio.to_thread(
                orchestrator.run,
                document_id=str(document.id),
                file_path=str(storage_path),
                filename=document.filename,
                mime_type=document.mime_type,
                language_preference="eng+hin",
                ocr_dpi=200,
                extraction_result=result,
            )
        except Exception as exc:
            logger.exception(
                "Document intelligence orchestration failed",
                extra={"document_id": str(document.id)},
            )
            orchestration_result = None

        document.language = (
            None
            if result.language == Language.UNKNOWN
            else result.language.value
        )
        # The original text and the normalized text are kept apart.
        # The original is what the file holds and the normalized is
        # what the downstream natural language processing works on.
        # Never silently discard extracted content if normalized text is empty.
        document.raw_text = result.raw_text
        document.normalized_text = (
            result.normalized_text
            if (result.normalized_text and result.normalized_text.strip())
            else (result.text if (result.text and result.text.strip()) else result.raw_text)
        )

        extracted_chunks = _page_aware_chunks(
            result.pages,
            document.normalized_text,
        )
        processing_metadata = build_processing_metadata(
            result,
            mime_type=document.mime_type,
        )
        processing_metadata["retryCount"] = retry_count
        if existing_meta.get("source_url"):
            processing_metadata["source_url"] = existing_meta["source_url"]
        if isinstance(intake_metadata, dict):
            processing_metadata["intakeMetadata"] = intake_metadata
        document.processing_metadata = processing_metadata


        if orchestration_result is not None:
            stage_records = [
                {
                    "stage": stage.stage.value,
                    "status": stage.status.value,
                    "duration_ms": stage.duration_ms,
                    "error": stage.error,
                    "warnings": stage.warnings,
                    "details": stage.details,
                }
                for stage in orchestration_result.stages
            ]
            orchestration_summary = {
                "document_intelligence": {
                    "overall_status": orchestration_result.overall_status.value,
                    "total_duration_ms": orchestration_result.total_duration_ms,
                    "stages": stage_records,
                }
            }
            if orchestration_result.canonical_document is not None:
                orchestration_summary["document_intelligence"][
                    "canonical_document"
                ] = orchestration_result.canonical_document.to_storage_dict()
            if orchestration_result.ner_result is not None:
                ner = orchestration_result.ner_result
                orchestration_summary["document_intelligence"]["legal_ner"] = {
                    "entities": [e.to_summary() for e in getattr(ner, "entities", [])],
                    "model_provider": getattr(ner, "model_provider", ""),
                    "model_id": getattr(ner, "model_id", ""),
                    "needs_review": getattr(ner, "needs_review", False),
                    "errors": getattr(ner, "errors", []),
                    "warnings": getattr(ner, "warnings", []),
                }
            if orchestration_result.classification_result is not None:
                cl = orchestration_result.classification_result
                if cl.primary_type and (not document.doc_type or document.doc_type == "OTHER"):
                    document.doc_type = cl.primary_type.upper()
                orchestration_summary["document_intelligence"][
                    "classification"
                ] = {
                    "primary_type": cl.primary_type,
                    "secondary_type": cl.secondary_type,
                    "legal_categories": cl.legal_categories,
                    "detected_language": cl.detected_language.value,
                    "evidence_spans": cl.evidence_spans,
                    "model_provider": cl.model_provider,
                    "model_id": cl.model_id,
                    "confidence": cl.confidence,
                    "needs_review": cl.needs_review,
                    "errors": cl.errors,
                    "warnings": cl.warnings,
                }
            if orchestration_result.precedent_analysis is not None:
                pa = orchestration_result.precedent_analysis
                orchestration_summary["document_intelligence"]["precedents"] = pa.get("precedents", [])
                orchestration_summary["document_intelligence"]["statutory_crosswalks"] = pa.get("statutory_crosswalks", [])
                orchestration_summary["document_intelligence"]["verbatim_citations"] = pa.get("verbatim_citations", [])
                orchestration_summary["document_intelligence"]["ai_analysis"] = pa.get("ai_analysis", {})
            if orchestration_result.roi_crops:
                orchestration_summary["document_intelligence"]["roi_crops"] = [
                    orchestrator.roi.to_storage_dict(c) for c in orchestration_result.roi_crops
                ]
            if orchestration_result.colpali_embeddings:
                orchestration_summary["document_intelligence"][
                    "colpali_embeddings"
                ] = [
                    orchestrator.colpali.to_storage_dict(e)
                    for e in orchestration_result.colpali_embeddings
                ]
            processing_metadata.update(orchestration_summary)

        page_metadata = {
            page.page_number: {
                "pageExtractionMethod": page.extraction_method,
                "pageQualityStatus": page.quality_status.value,
                "pageLanguage": page.language.value,
                "pageCharacterCount": page.char_count,
                "pageWordCount": page.word_count if page.is_ocr else None,
                "pageOcrConfidence": page.ocr_confidence,
                "pageWarnings": page.warnings,
                "pageErrors": page.errors,
            }
            for page in result.pages
        }

        # Prepare replacement database chunks with chunk-scoped metadata only (M4-20)
        new_chunks = [
            DocumentChunk(
                document_id=document.id,
                case_id=document.case_id,
                chunk_index=index,
                page_number=page_number,
                text=text,
                metadata_={
                    "filename": document.filename,
                    "chunking_method": "character_overlap",
                    "extraction_method": result.extraction_method,
                    **(page_metadata.get(page_number, {}) if page_number is not None else {}),
                    **(chunk_metadata or {}),
                },
            )
            for index, (page_number, text) in enumerate(extracted_chunks)
        ]

        # Stage replacement chunks in the current transaction.
        # The previous PostgreSQL chunks remain recoverable until commit.
        await db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.document_id == document.id
            )
        )

        db.add_all(new_chunks)

        # Assign database-generated IDs before indexing.
        await db.flush()

        # Generate embeddings before changing the existing external index.
        vectors = []

        if indexing_enabled and new_chunks:
            vectors = await _generate_embeddings(
                [chunk.text for chunk in new_chunks],
                embedding_service,
            )

        if indexing_enabled:
            # Ensure the target Qdrant collection exists.
            await qdrant_store.initialize()

            # Replace the existing external index.
            #
            # Important: Qdrant and the in-memory BM25 index do not
            # participate in the PostgreSQL transaction. If indexing
            # fails, cleanup is attempted in the exception handler.
            await _remove_external_indexes(
                document.id,
                qdrant_store,
                keyword_search,
            )

            await _upsert_qdrant_chunks(
                document=document,
                chunks=new_chunks,
                vectors=vectors,
                embedding_service=embedding_service,
                qdrant_store=qdrant_store,
            )

            # Index keywords only after Qdrant writes have completed.
            keyword_chunks = _build_keyword_chunks(
                document,
                new_chunks,
            )

            if keyword_chunks:
                keyword_search.index_chunks(keyword_chunks)

        await _handoff_to_agents(
            doc_agent=doc_agent,
            result=result,
            document=document,
            classification_service=classification_service,
            entity_service=entity_service,
            chunks=new_chunks,
        )

        # A document that was only read in part, or that was read but
        # is not good enough to be trusted, is held for a person. It is
        # never reported as processed when it was not.
        document.status = _DOCUMENT_STATUS_BY_RESULT.get(
            result.status,
            "REVIEW_REQUIRED",
        )

        # Persist the document text, chunks, and final status.
        await db.commit()
        await db.refresh(document)
        cleanup_decrypted_path(storage_path)

        logger.info(
            "Document processing completed",
            extra={
                "operation": "document_processing",
                "document_id": str(document.id),
                "case_id": str(document.case_id),
                "chunk_count": len(new_chunks),
                "language": document.language,
                "extraction_method": result.extraction_method,
                "indexing_enabled": indexing_enabled,
                "status": document.status,
            },
        )

        return document

    except Exception as exc:
        cleanup_decrypted_path(storage_path)
        # Restore the PostgreSQL state if processing or indexing fails.
        await db.rollback()

        error_detail = str(exc) or "Document processing failed."
        if str(storage_path) in error_detail:
            error_detail = error_detail.replace(str(storage_path), document.filename)

        if indexing_enabled:
            # External indexes cannot be rolled back with PostgreSQL.
            # Attempt cleanup of both Qdrant and BM25 independently so
            # that a failure in one does not prevent the other from being
            # cleaned. Log each failure individually for diagnostics.
            cleanup_errors: list[Exception] = []
            try:
                await _remove_external_indexes(
                    document_id,
                    qdrant_store,
                    keyword_search,
                )
            except Exception as cleanup_exc:  # noqa: BLE001
                cleanup_errors.append(cleanup_exc)
                logger.exception(
                    "External index cleanup failed after processing error",
                    extra={"document_id": str(document_id)},
                )

        # Record failure separately after the rollback. Retry up to 3
        # times to ensure the document is marked FAILED even under
        # transient DB errors.
        marked_failed = False
        for _attempt in range(3):
            try:
                current_document = await db.scalar(
                    select(Document).where(Document.id == document_id)
                )

                if current_document is not None:
                    current_document.status = "FAILED"
                    current_document.processing_metadata = {
                        **(current_document.processing_metadata or {}),
                        "processingStatus": "failed",
                        "processingStage": "processing_failed",
                        "retryCount": retry_count,
                        "errors": [error_detail],
                        **(
                            {"intakeMetadata": intake_metadata}
                            if isinstance(intake_metadata, dict)
                            else {}
                        ),
                    }
                    await db.commit()
                    marked_failed = True
                break
            except Exception:
                await db.rollback()
                logger.exception(
                    "Failed to mark document as FAILED (attempt %d)",
                    _attempt + 1,
                    extra={"document_id": str(document_id)},
                )

        if not marked_failed:
            logger.error(
                "Document could not be marked as FAILED after retries",
                extra={"document_id": str(document_id)},
            )

        logger.exception(
            "Document processing failed",
            extra={"document_id": str(document_id)},
        )
        raise


async def _handoff_to_agents(
    *,
    doc_agent: Any,
    result: Any,
    document: Document,
    classification_service: Any,
    entity_service: Any,
    chunks: list[DocumentChunk] | None = None,
) -> None:
    """Hand the extracted text to the agents that own the next step.

    The agents that are not available are reported as warnings. The
    document is not held back because one of them could not answer.
    """

    if classification_service is None and entity_service is None:
        return

    handoff = await asyncio.to_thread(
        doc_agent.handoff,
        result,
        entity_service=entity_service,
        classification_service=classification_service,
    )

    document_type = _document_type(handoff, result)

    if document_type:
        document.document_type = document_type

    for warning in handoff.warnings:
        logger.warning(
            warning,
            extra={"document_id": str(document.id)},
        )

    await _write_entities_to_graph(
        document=document,
        handoff=handoff,
        entity_service=entity_service,
        chunks=chunks or [],
    )


def _document_type(handoff: Any, result: Any) -> str | None:
    """Return the type of the document, when it can be told.

    The label the model answered with is the subject matter of the
    document. It is a document type only when it names one. When it
    does not, the deterministic baseline of the classification agent
    looks for the words the text holds. A document whose type is
    neither is left without a type: an unknown type is not reported as
    another type.
    """

    from backend.agents.document_classification.heuristics import (
        predict_document_type,
    )
    from backend.agents.document_classification.taxonomy import (
        document_type_for_label,
    )

    label = getattr(handoff, "document_label", None)

    if isinstance(label, str) and label.strip():
        canonical = document_type_for_label(label)

        if canonical:
            return canonical[:50]

    text = getattr(result, "normalized_text", None) or getattr(
        result, "text", ""
    )

    candidate, _ = predict_document_type(text or "")

    if candidate is None:
        return None

    return candidate.document_type[:50]


async def _write_entities_to_graph(
    *,
    document: Document,
    handoff: Any,
    entity_service: Any,
    chunks: list[DocumentChunk],
) -> None:
    """Write the legal entities of a document to the knowledge graph.

    The graph keeps the ownership of a document, so the write needs
    the case the document belongs to. A graph that is not configured
    is not an error: the entities stay in the document itself.
    """

    writer = getattr(entity_service, "persist_to_graph", None)

    if not callable(writer):
        return

    extraction = (handoff.extra or {}).get("legal_entity")

    if not extraction:
        return

    from backend.agents.legal_entity.schemas import EntityExtractionResult
    from backend.agents.legal_entity.service import (
        ChunkReference,
        GraphWriteContext,
    )

    try:
        result = EntityExtractionResult.model_validate(extraction)
    except Exception: 
        logger.warning(
            "The legal entities could not be written to the graph.",
            extra={"document_id": str(document.id)},
        )
        return

    context = GraphWriteContext(
        document_id=str(document.id),
        case_id=str(document.case_id),
        filename=document.filename,
        language=document.language or "en",
        chunks=tuple(
            ChunkReference(
                chunk_id=str(chunk.id),
                page_number=chunk.page_number,
                text=chunk.text,
            )
            for chunk in chunks
        ),
    )

    try:
        warnings = await writer(result, context)
    except Exception:  
        logger.warning(
            "The legal entities could not be written to the graph.",
            extra={"document_id": str(document.id)},
        )
        return

    for warning in warnings or []:
        logger.warning(
            warning,
            extra={"document_id": str(document.id)},
        )
