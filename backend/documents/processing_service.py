
import asyncio
from pathlib import Path
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.models import Document, DocumentChunk
from backend.documents.chunker import chunk_text
from backend.documents.processor import process_document
from backend.documents.language_detector import detect_language

async def process_stored_document(
    document_id: UUID,
    db: AsyncSession,
) -> Document:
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

    document.status = "PROCESSING"
    await db.commit()

    try:
        result = await asyncio.to_thread(
            process_document,
            storage_path,
        )

        document.language = detect_language(result.text)

        document.raw_text = result.text
        document.normalized_text = result.text

        # Split text into overlapping chunks.
        chunks = chunk_text(result.text)

        # Replace existing chunks so reprocessing does not duplicate them.
        await db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.document_id == document.id
            )
        )

        db.add_all(
            [
                DocumentChunk(
                    document_id=document.id,
                    case_id=document.case_id,
                    chunk_index=index,
                    page_number=None,
                    text=chunk,
                    metadata_={
                        "filename": document.filename,
                        "chunking_method": "character_overlap",
                    },
                )
                for index, chunk in enumerate(chunks)
            ]
        )

        document.status = (
            "REVIEW_REQUIRED"
            if result.needs_review
            else "PROCESSED"
        )

        # Commit text, chunks, and status together.
        await db.commit()
        await db.refresh(document)

        return document

    except Exception:
        await db.rollback()

        try:
            current_document = await db.scalar(
                select(Document).where(Document.id == document_id)
            )

            if current_document is not None:
                current_document.status = "FAILED"
                await db.commit()

        except Exception:
            await db.rollback()

        raise
