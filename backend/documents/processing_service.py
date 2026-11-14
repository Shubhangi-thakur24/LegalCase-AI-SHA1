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
from backend.document_intelligence.service import build_processing_metadata

logger = logging.getLogger(__name__)

# How the outcome of the extraction is reported on the document.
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
    """Remove all indexed chunks belonging to a document."""
    errors = []

    if qdrant_store is not None:
        try:
            await qdrant_store.delete_document(document_id)
        except Exception as exc:
            errors.append(exc)

    if keyword_search is not None:
        try:
            keyword_search.remove_document(str(document_id))
        except Exception as exc:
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
    whole and its chunks carry no page number.
    """

    chunks: list[tuple[int | None, str]] = []

    if pages:
        for page in pages:
            for page_chunk in chunk_text(page.text):
                chunks.append((page.page_number, page_chunk))

        return chunks

    for document_chunk in chunk_text(text):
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
    from backend.agent_orchestration.agents.doc_agent import DocAgent

    document = await db.scalar(
        select(Document).where(Document.id == document_id)
    )

    if document is None:
        raise ValueError("Document not found")

    storage_path = Path(document.storage_path)

    if not storage_path.is_file():
        document.status = "FAILED"
        await db.commit()
        raise FileNotFoundError("Stored document file not found")

    services = (
        embedding_service,
        qdrant_store,
        keyword_search,
    )

    if any(service is not None for service in services) and not all(
        service is not None for service in services
    ):
        raise ValueError(
            "embedding_service, qdrant_store, and keyword_search "
            "must either all be provided or all be omitted."
        )

    indexing_enabled = all(service is not None for service in services)

    if doc_agent is None:
        doc_agent = DocAgent()

    document.status = "PROCESSING"
    await db.commit()

    try:
        # Read the document with the document intelligence agent.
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

        document.language = (
            None
            if result.language == Language.UNKNOWN
            else result.language.value
        )
        # The original text and the normalized text are kept apart.
        # The original is what the file holds and the normalized is
        # what the downstream natural language processing works on.
        document.raw_text = result.raw_text
        document.normalized_text = result.normalized_text

        extracted_chunks = _page_aware_chunks(
            result.pages,
            result.normalized_text,
        )

        # The record of how the document was read is stored with the
        # chunks, so the extraction metadata outlives the request.
        processing_metadata = build_processing_metadata(
            result,
            mime_type=document.mime_type,
        )

        # Prepare replacement database chunks.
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
                    **processing_metadata,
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

    except Exception:
        # Restore the PostgreSQL state if processing or indexing fails.
        await db.rollback()

        if indexing_enabled:
            # External indexes cannot be rolled back with PostgreSQL.
            # Best-effort cleanup prevents incomplete replacement indexes
            # from remaining searchable.
            try:
                await _remove_external_indexes(
                    document_id,
                    qdrant_store,
                    keyword_search,
                )
            except Exception:
                logger.exception(
                    "External index cleanup failed after processing error",
                    extra={"document_id": str(document_id)},
                )

        # Record failure separately after the rollback.
        try:
            current_document = await db.scalar(
                select(Document).where(Document.id == document_id)
            )

            if current_document is not None:
                current_document.status = "FAILED"
                await db.commit()

        except Exception:
            await db.rollback()
            logger.exception(
                "Failed to mark document as FAILED",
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

    if handoff.document_label:
        document.document_type = handoff.document_label[:50]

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

    from backend.legal_entity.schemas import EntityExtractionResult
    from backend.legal_entity.service import (
        ChunkReference,
        GraphWriteContext,
    )

    try:
        result = EntityExtractionResult.model_validate(extraction)
    except Exception:  # noqa: BLE001 - the write is not worth failing for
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
    except Exception:  # noqa: BLE001 - the write is not worth failing for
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