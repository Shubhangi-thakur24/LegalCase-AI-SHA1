"""Attach a real Open India Law judgment to one account's private case workspace."""

import argparse
import asyncio
from datetime import date

from sqlalchemy import func, or_, select

from backend.database.models import Case, Document, DocumentChunk, User
from backend.database.models.library_catalog import LibraryCatalogDocument
from backend.database.session import SessionLocal
from backend.documents.processing_service import process_stored_document
from backend.documents.storage import store_bytes

SOURCE_CASE_ID = "2021_INSC_284"


async def seed(email: str) -> None:
    async with SessionLocal() as db:
        user = await db.scalar(select(User).where(func.lower(User.email) == email.lower()))
        if not user:
            raise SystemExit("The requested account was not found; no data was written.")

        records = list((await db.scalars(
            select(LibraryCatalogDocument)
            .where(
                LibraryCatalogDocument.source_identifier.like("open_india_law:%"),
                LibraryCatalogDocument.metadata_json["case_id"].as_string() == SOURCE_CASE_ID,
                LibraryCatalogDocument.language == "en",
                LibraryCatalogDocument.full_text.is_not(None),
                LibraryCatalogDocument.source_url.is_not(None),
            )
            .order_by(LibraryCatalogDocument.metadata_json["chunk_id"].as_string())
        )).all())
        if not records:
            raise SystemExit("The sourced judgment text is not available; no data was written.")

        title = records[0].title
        citation = records[0].citation_or_number
        metadata = records[0].metadata_json or {}
        case = await db.scalar(select(Case).where(Case.owner_id == user.id, Case.citation == citation))
        if case is None:
            decision_date = metadata.get("decision_date")
            case = Case(
                owner_id=user.id,
                title=title[:255],
                language="en",
                status="CLOSED",
                security_level="PRIVATE",
                case_type="Supreme Court judgment",
                court_name="Supreme Court of India",
                case_number=SOURCE_CASE_ID,
                citation=citation,
                parties=title,
                judges=", ".join(metadata.get("judges") or []) or None,
                judgment_date=date.fromisoformat(decision_date) if decision_date else None,
            )
            db.add(case)
            await db.flush()

        source_document_id = f"open_india_law:{SOURCE_CASE_ID}"
        source_metadata = {
            "source_provider": "Open India Law",
            "source_case_id": SOURCE_CASE_ID,
            "source_document_id": source_document_id,
            "source_url": records[0].source_url,
            "citation": citation,
            "copyright_license": records[0].copyright_license,
            "attribution": (records[0].metadata_json or {}).get("attribution"),
            "source_chunk_count": len(records),
        }
        document = await db.scalar(
            select(Document).where(
                Document.case_id == case.id,
                or_(
                    Document.processing_metadata["source_document_id"].as_string() == source_document_id,
                    Document.filename == f"{SOURCE_CASE_ID}_Open_India_Law.txt",
                ),
            )
        )
        if document is None:
            text = "\n\n".join(record.full_text.strip() for record in records if record.full_text and record.full_text.strip())
            first = records[0]
            stored = await store_bytes(
                f"{SOURCE_CASE_ID}_Open_India_Law.txt",
                text.encode("utf-8"),
                content_type="text/plain",
            )
            document = Document(
                case_id=case.id,
                uploaded_by=user.id,
                filename=stored.original_filename[:255],
                original_filename=stored.original_filename,
                mime_type=stored.content_type,
                file_size=stored.size_bytes,
                storage_path=str(stored.storage_path),
                document_type="JUDGMENT",
                language="en",
                status="UPLOADED",
                raw_text=text,
                normalized_text=text,
                title=title[:512],
                verification_status="VERIFIED_AUTHORIZED",
                full_text_status="COMPLETE_FULL_TEXT",
                processing_metadata={
                    **source_metadata,
                    "source_document_ids": [record.doc_id for record in records],
                    "processingStatus": "queued",
                },
            )
            db.add(document)
            await db.commit()
            await db.refresh(document)
            print(f"Seeded case {case.id} with {len(records)} source chunks ({len(text):,} characters).")
        else:
            print(f"Found existing sourced document {document.id}; will not create a duplicate.")

        document.processing_metadata = {**(document.processing_metadata or {}), **source_metadata}
        chunks = list((await db.scalars(select(DocumentChunk).where(DocumentChunk.document_id == document.id))).all())
        for chunk in chunks:
            chunk.metadata_json = {**(chunk.metadata_json or {}), **source_metadata}
        await db.commit()

        if document.status in {"PROCESSED", "REVIEW_REQUIRED"} and chunks:
            print(f"Document is already processed: {document.id}")
            return

        try:
            await process_stored_document(document.id, db, chunk_metadata=source_metadata)
            document.processing_metadata = {**(document.processing_metadata or {}), **source_metadata}
            await db.commit()
            print(f"Document processing finished with status {document.status}.")
        except Exception as exc:
            await db.rollback()
            print(f"Document is saved but processing failed ({type(exc).__name__}); retry it from the case workspace.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True, help="Account that owns the private demo case")
    asyncio.run(seed(parser.parse_args().email.strip()))
