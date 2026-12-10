"""Integrated Legal Library & Document Reader APIs: resolve, view, stream, save, summarize, and Q&A."""

from __future__ import annotations

import asyncio
import logging
import mimetypes
import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.case_permission import get_authorized_case
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import Document, DocumentChunk, User
from backend.database.models.library_catalog import LibraryCatalogDocument
from backend.database.models.library_upload import LibraryUpload
from backend.database.models.personal_library import LibraryBookmark
from backend.database.session import get_db
from backend.documents.chunker import chunk_text
from backend.documents.storage import read_resolved_document_bytes, store_bytes
from backend.rag.retrieval.keyword_search import BilingualKeywordSearch
from backend.services.document_resolution import (
    DocumentResolutionService,
    doc_id_to_qdrant_uuid,
)
from backend.services.ecourts_factory import get_ecourts_client

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/library", tags=["Integrated Legal Library"])


class ResolveDocumentRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2000)
    title: Optional[str] = Field(default=None, max_length=500)
    language: str = Field(default="eng+hin", max_length=20)


class SaveToLibraryRequest(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=2000)
    category: Optional[str] = Field(default=None, max_length=100)


class AskDocumentRequest(BaseModel):
    question: str = Field(min_length=2, max_length=4000)
    language: str = Field(default="en", max_length=10)
    top_k: int = Field(default=6, ge=1, le=12)


class SummarizeDocumentRequest(BaseModel):
    language: str = Field(default="en", max_length=10)


class AddToCaseRequest(BaseModel):
    case_id: uuid.UUID


async def _ensure_indexing_services(request: Request) -> tuple[Any, Any, Any]:
    state = getattr(request.app, "state", None)
    if state is None:
        return None, None, None
    qdrant_store = getattr(state, "qdrant_store", None)
    embedding_svc = getattr(state, "embedding_service", None)
    keyword_search = getattr(state, "keyword_search", None)
    if qdrant_store is None and getattr(state, "qdrant_available", False):
        try:
            from backend.services.case_chat_factory import get_case_chat_service
            await get_case_chat_service(request)
            qdrant_store = getattr(state, "qdrant_store", None)
            embedding_svc = getattr(state, "embedding_service", None)
            keyword_search = getattr(state, "keyword_search", None)
        except Exception:
            pass
    return qdrant_store, embedding_svc, keyword_search


def _catalog_to_reader_payload(
    row: LibraryCatalogDocument,
    *,
    saved_to_library: bool = False,
) -> dict[str, Any]:
    meta = dict(row.metadata_json or {})
    pages_text = meta.get("pages") or []
    full_text = row.full_text or ""
    if not pages_text and full_text:
        pages_text = [{"page_number": 1, "text": full_text, "method": "text"}]
    has_original_file = bool(row.storage_path)
    return {
        "doc_id": row.doc_id,
        "title": row.title,
        "category": row.category,
        "court": row.court_or_authority,
        "citation": row.citation_or_number,
        "case_number": row.case_number,
        "judgment_date": row.publication_date,
        "bench": row.bench,
        "source_domain": row.source_domain,
        "original_url": row.original_url or row.source_url,
        "resolved_document_url": row.resolved_document_url or row.source_url,
        "source_classification": row.source_classification,
        "retrieval_status": row.retrieval_status,
        "availability_message": meta.get("availability_message") or ("Extracted successfully." if full_text else "Original document unavailable."),
        "verification_status": row.verification_status,
        "completeness_status": row.completeness_status,
        "mime_type": row.mime_type,
        "page_count": row.page_count or len(pages_text) or None,
        "language": row.language,
        "full_text": full_text,
        "pages_text": pages_text,
        "provisions": meta.get("provisions") or [],
        "ocr_used": bool(meta.get("ocr_used")),
        "truncated": bool(meta.get("truncated")),
        "has_readable_document": bool(full_text.strip()),
        "has_original_file": has_original_file,
        "file_url": f"/api/v1/library/documents/{row.doc_id}/file" if has_original_file else None,
        "reader_url": f"/api/v1/library/documents/{row.doc_id}",
        "saved_to_library": saved_to_library,
        "retrieval_timestamp": row.retrieval_timestamp.isoformat() if row.retrieval_timestamp else None,
        "processing_errors": row.processing_errors or [],
    }


async def _load_catalog_or_upload(
    doc_id: str,
    user: User,
    db: AsyncSession,
) -> tuple[Optional[LibraryCatalogDocument], Optional[LibraryUpload]]:
    row = await db.scalar(
        select(LibraryCatalogDocument).where(LibraryCatalogDocument.doc_id == doc_id)
    )
    if row is not None:
        return row, None
    if doc_id.startswith("user-upload:"):
        try:
            uid = uuid.UUID(doc_id.split(":", 1)[1])
            upload = await db.scalar(
                select(LibraryUpload).where(
                    LibraryUpload.id == uid,
                    LibraryUpload.user_id == user.id,
                )
            )
            return None, upload
        except ValueError:
            pass
    return None, None


@router.post("/documents/resolve")
@limiter.limit("20/minute")
async def resolve_legal_document(
    request: Request,
    payload: ResolveDocumentRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Resolve, download, extract, verify, persist, and index an external legal document URL."""
    resolver = DocumentResolutionService()
    resolved = await resolver.resolve_and_extract(
        payload.url,
        title=payload.title,
        language=payload.language,
    )
    qdrant_store, embedding_svc, keyword_search = await _ensure_indexing_services(request)
    row = await resolver.persist_document(
        db,
        resolved,
        qdrant_store=qdrant_store,
        embedding_service=embedding_svc,
        keyword_search=keyword_search,
    )
    saved = await db.scalar(
        select(LibraryBookmark).where(
            LibraryBookmark.user_id == user.id,
            LibraryBookmark.doc_id == row.doc_id,
        )
    )
    return _catalog_to_reader_payload(row, saved_to_library=saved is not None)


@router.get("/saved")
async def list_saved_library_documents(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    """List documents saved to the user's Legal Library with unified status and file metadata."""
    bookmarks = (
        await db.execute(
            select(LibraryBookmark)
            .where(LibraryBookmark.user_id == user.id)
            .order_by(desc(LibraryBookmark.saved_at))
        )
    ).scalars().all()
    if not bookmarks:
        return []

    doc_ids = [b.doc_id for b in bookmarks]
    catalog_rows = (
        await db.execute(
            select(LibraryCatalogDocument).where(LibraryCatalogDocument.doc_id.in_(doc_ids))
        )
    ).scalars().all()
    by_id = {r.doc_id: r for r in catalog_rows}

    items: list[dict[str, Any]] = []
    for bm in bookmarks:
        row = by_id.get(bm.doc_id)
        if row is not None:
            payload = _catalog_to_reader_payload(row, saved_to_library=True)
            payload["saved_at"] = bm.saved_at.isoformat() if bm.saved_at else None
            payload["notes"] = bm.notes
            payload["excerpt"] = (row.full_text or "")[:400]
            items.append(payload)
        else:
            items.append({
                "doc_id": bm.doc_id,
                "title": bm.title,
                "category": bm.category or "judgment",
                "court": bm.court,
                "citation": bm.citation,
                "source_classification": "UNVERIFIED",
                "retrieval_status": "DISCOVERED",
                "has_readable_document": False,
                "has_original_file": False,
                "saved_to_library": True,
                "saved_at": bm.saved_at.isoformat() if bm.saved_at else None,
                "notes": bm.notes,
                "excerpt": "",
            })
    return items


@router.get("/documents/{doc_id}")
async def get_library_document(
    request: Request,
    doc_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Fetch a resolved legal document, eCourts record, or personal upload for the shared reader."""
    row, upload = await _load_catalog_or_upload(doc_id, user, db)
    if row is None and doc_id.startswith("ecourts:case:"):
        cnr = doc_id.split("ecourts:case:", 1)[1]
        client = get_ecourts_client(request)
        resolver = DocumentResolutionService()
        resolved = await resolver.resolve_ecourts_case(client, cnr)
        qdrant_store, embedding_svc, keyword_search = await _ensure_indexing_services(request)
        row = await resolver.persist_document(
            db,
            resolved,
            qdrant_store=qdrant_store,
            embedding_service=embedding_svc,
            keyword_search=keyword_search,
        )
    elif row is None and doc_id.startswith("ecourts:act:"):
        parts = doc_id.split(":", 3)
        if len(parts) == 4:
            _, _, key, number = parts
            client = get_ecourts_client(request)
            if client.config.is_available:
                raw = await client.get_act_section(key, number)
                data = raw.get("data") or {}
                act = data.get("act") or {}
                sec = data.get("section") or {}
                act_title = act.get("title") or f"Act {key}"
                heading = sec.get("heading") or ""
                text = (sec.get("text") or "").strip()
                full_text = f"{act_title}\nSection {sec.get('number', number)}: {heading}\n\n{text}".strip()
                return {
                    "doc_id": doc_id,
                    "title": f"{act_title} — Section {number}: {heading}".strip(": "),
                    "category": "bare_acts",
                    "court": "India Code / eCourts Legislation",
                    "citation": f"Act {key}, Section {number}",
                    "source_classification": "AUTHORIZED_REPOSITORY",
                    "retrieval_status": "VERIFIED" if text else "UNAVAILABLE",
                    "availability_message": "Statutory provision text retrieved." if text else "Original document content is not available from the connected source.",
                    "mime_type": "text/plain",
                    "page_count": 1 if text else None,
                    "full_text": full_text if text else "",
                    "pages_text": [{"page_number": 1, "text": full_text, "method": "ecourts_legislation"}] if text else [],
                    "has_readable_document": bool(text),
                    "has_original_file": False,
                    "saved_to_library": False,
                    "original_url": sec.get("official_reference_url") or sec.get("url"),
                }

    if row is not None:
        saved = await db.scalar(
            select(LibraryBookmark).where(
                LibraryBookmark.user_id == user.id,
                LibraryBookmark.doc_id == row.doc_id,
            )
        )
        return _catalog_to_reader_payload(row, saved_to_library=saved is not None)

    if upload is not None:
        return {
            "doc_id": f"user-upload:{upload.id}",
            "title": upload.title,
            "category": upload.category,
            "court": "My Library Upload",
            "citation": upload.filename,
            "source_classification": "USER_UPLOADED",
            "retrieval_status": "PARTIALLY_EXTRACTED" if (upload.processing_metadata or {}).get("truncated") else "VERIFIED",
            "availability_message": "Uploaded document ready.",
            "mime_type": upload.mime_type,
            "page_count": upload.page_count,
            "full_text": upload.full_text,
            "pages_text": [{"page_number": 1, "text": upload.full_text, "method": "upload"}],
            "has_readable_document": bool(upload.full_text.strip()),
            "has_original_file": bool(upload.storage_path),
            "file_url": f"/api/v1/library/documents/user-upload:{upload.id}/file",
            "reader_url": f"/api/v1/library/documents/user-upload:{upload.id}",
            "saved_to_library": True,
        }

    raise HTTPException(status_code=404, detail="Legal document not found.")


@router.get("/documents/{doc_id}/file")
async def stream_library_document_file(
    doc_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Stream the original stored PDF/HTML document inline for the document reader."""
    row, upload = await _load_catalog_or_upload(doc_id, user, db)
    storage_path = row.storage_path if row is not None else (upload.storage_path if upload is not None else None)
    mime_type = (row.mime_type if row is not None else (upload.mime_type if upload is not None else None)) or "application/pdf"
    filename = (upload.filename if upload is not None else f"{doc_id}.pdf")

    if not storage_path:
        raise HTTPException(status_code=404, detail="Original document file is not available in storage.")

    try:
        content = await asyncio.to_thread(read_resolved_document_bytes, storage_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Original document file could not be found in storage.") from None

    guessed, _ = mimetypes.guess_type(filename)
    media_type = mime_type or guessed or "application/pdf"
    if media_type == "text/html" and not filename.endswith((".html", ".htm")):
        filename = f"{doc_id}.html"
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/documents/{doc_id}/pages/{page_num}/image")
async def stream_library_document_page_image(
    doc_id: str,
    page_num: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Render an exact original PDF page as PNG for crisp in-app viewing across all browsers."""
    if page_num < 1 or page_num > 500:
        raise HTTPException(status_code=400, detail="page_num must be between 1 and 500.")
    row, upload = await _load_catalog_or_upload(doc_id, user, db)
    storage_path = row.storage_path if row is not None else (upload.storage_path if upload is not None else None)
    if not storage_path:
        raise HTTPException(status_code=404, detail="Original PDF file is unavailable.")
    try:
        content = await asyncio.to_thread(read_resolved_document_bytes, storage_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Original PDF file not found.") from None

    def _render_png(pdf_bytes: bytes, pno: int) -> bytes:
        import pymupdf
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf_doc:
            if pno > len(pdf_doc):
                raise HTTPException(status_code=404, detail="Page out of range.")
            pix = pdf_doc.load_page(pno - 1).get_pixmap(dpi=144)
            return pix.tobytes("png")

    png_bytes = await asyncio.to_thread(_render_png, content, page_num)
    return Response(content=png_bytes, media_type="image/png")


@router.post("/documents/{doc_id}/save", status_code=status.HTTP_201_CREATED)
async def save_document_to_library(
    doc_id: str,
    payload: SaveToLibraryRequest | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Save a resolved Legal Research document to the user's Legal Library without duplicating storage."""
    row = await db.scalar(
        select(LibraryCatalogDocument).where(LibraryCatalogDocument.doc_id == doc_id)
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Document must be resolved before saving to Legal Library.")

    existing = await db.scalar(
        select(LibraryBookmark).where(
            LibraryBookmark.user_id == user.id,
            LibraryBookmark.doc_id == row.doc_id,
        )
    )
    if existing is None:
        existing = LibraryBookmark(
            user_id=user.id,
            doc_id=row.doc_id,
            title=row.title[:500],
            citation=row.citation_or_number[:500] if row.citation_or_number else None,
            category=(payload.category if payload and payload.category else row.category)[:100],
            court=row.court_or_authority[:200] if row.court_or_authority else None,
            notes=payload.notes if payload else None,
        )
        db.add(existing)
        await db.commit()
        await db.refresh(existing)

    return {
        "saved": True,
        "doc_id": row.doc_id,
        "bookmark_id": str(existing.id),
        "title": row.title,
        "reader_url": f"/api/v1/library/documents/{row.doc_id}",
    }


@router.post("/documents/{doc_id}/add-to-case", status_code=status.HTTP_201_CREATED)
async def add_library_document_to_case(
    request: Request,
    doc_id: str,
    payload: AddToCaseRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Import a verified/extracted Legal Research or Library document into an authorized Case."""
    await get_authorized_case(
        case_id=payload.case_id,
        user=user,
        db=db,
        allowed_roles={"EDITOR"},
    )
    row, _ = await _load_catalog_or_upload(doc_id, user, db)
    if row is None or not (row.full_text or "").strip():
        raise HTTPException(
            status_code=422,
            detail="Original document content is unavailable for import into a case.",
        )

    content_hash = row.content_hash
    if content_hash:
        existing_doc = await db.scalar(
            select(Document).where(
                Document.case_id == payload.case_id,
                Document.content_hash == content_hash,
            )
        )
        if existing_doc is not None:
            return {
                "added": True,
                "duplicate": True,
                "case_id": str(payload.case_id),
                "document_id": str(existing_doc.id),
                "title": existing_doc.filename,
            }

    raw_bytes: bytes | None = None
    ext = ".txt"
    mime_type = "text/plain"
    if row.storage_path and row.mime_type == "application/pdf":
        try:
            raw_bytes = await asyncio.to_thread(read_resolved_document_bytes, row.storage_path)
            ext = ".pdf"
            mime_type = "application/pdf"
        except Exception:
            raw_bytes = None

    if raw_bytes is None:
        raw_bytes = (row.full_text or "").encode("utf-8")
        ext = ".txt"
        mime_type = "text/plain"

    safe_base = "".join(ch if ch.isalnum() or ch in (" ", "-", "_") else "_" for ch in (row.title or doc_id))[:120].strip() or doc_id
    try:
        stored = await store_bytes(f"{safe_base}{ext}", raw_bytes, content_type=mime_type)
    except ValueError:
        raw_bytes = (row.full_text or "").encode("utf-8")
        ext = ".txt"
        mime_type = "text/plain"
        stored = await store_bytes(f"{safe_base}{ext}", raw_bytes, content_type=mime_type)

    meta = dict(row.metadata_json or {})
    pages = meta.get("pages") or [{"page_number": 1, "text": row.full_text}]
    case_doc = Document(
        case_id=payload.case_id,
        uploaded_by=user.id,
        filename=f"{safe_base}{ext}"[:255],
        original_filename=f"{safe_base}{ext}"[:512],
        storage_path=str(stored.storage_path),
        file_size=stored.size_bytes,
        mime_type=stored.content_type,
        document_type="JUDGMENT" if "court" in (row.category or "").lower() or "judgment" in (row.category or "").lower() else "STATUTE",
        language=row.language or "en",
        status="PROCESSED" if row.retrieval_status == "VERIFIED" else "REVIEW_REQUIRED",
        page_count=row.page_count or len(pages) or 1,
        raw_text=row.full_text,
        normalized_text=row.full_text,
        title=row.title[:512],
        verification_status=row.verification_status or "UNVERIFIED",
        full_text_status=row.completeness_status or "COMPLETE_FULL_TEXT",
        content_hash=content_hash,
        processing_metadata={
            "library_doc_id": row.doc_id,
            "original_url": row.original_url or row.source_url,
            "resolved_document_url": row.resolved_document_url,
            "source_classification": row.source_classification,
            "court": row.court_or_authority,
            "citation": row.citation_or_number,
            "pages": [{"pageNumber": p.get("page_number", 1)} for p in pages],
        },
    )
    db.add(case_doc)
    await db.flush()

    chunks_to_index: list[DocumentChunk] = []
    idx = 0
    for p in pages:
        pno = p.get("page_number") or 1
        p_txt = (p.get("text") or "").strip()
        if not p_txt:
            continue
        for c_txt in chunk_text(p_txt):
            if not c_txt.strip():
                continue
            chunks_to_index.append(
                DocumentChunk(
                    document_id=case_doc.id,
                    case_id=payload.case_id,
                    chunk_index=idx,
                    text=c_txt.strip(),
                    token_count=len(c_txt.split()),
                    page_number=pno,
                    metadata_json={
                        "library_doc_id": row.doc_id,
                        "original_url": row.original_url or row.source_url,
                        "source_classification": row.source_classification,
                    },
                )
            )
            idx += 1
            if idx >= 250:
                break
        if idx >= 250:
            break

    db.add_all(chunks_to_index)
    await db.commit()
    await db.refresh(case_doc)

    # Index into Qdrant + BM25 for Case Chat & Case Research
    qdrant_store, embedding_svc, keyword_search = await _ensure_indexing_services(request)
    if keyword_search is not None and chunks_to_index:
        try:
            keyword_search.index_chunks([
                {
                    "chunk_id": str(c.id),
                    "document_id": str(case_doc.id),
                    "case_id": str(payload.case_id),
                    "chunk_index": c.chunk_index,
                    "page_number": c.page_number,
                    "text": c.text,
                    "language": case_doc.language,
                    "document_type": case_doc.document_type,
                }
                for c in chunks_to_index
            ])
        except Exception:
            pass
    if qdrant_store is not None and embedding_svc is not None and chunks_to_index:
        try:
            from backend.vectorstore.qdrant_service import upsert_chunks_batch

            vectors = await asyncio.to_thread(
                embedding_svc.embed_documents,
                [c.text for c in chunks_to_index],
            )
            await qdrant_store.initialize()
            await upsert_chunks_batch(
                qdrant_store.client,
                [
                    {
                        "chunk_id": c.id,
                        "document_id": case_doc.id,
                        "case_id": payload.case_id,
                        "chunk_index": c.chunk_index,
                        "text": c.text,
                        "vector": vec,
                        "page_number": c.page_number,
                        "metadata": c.metadata_json,
                        "model_name": embedding_svc.model_name,
                    }
                    for c, vec in zip(chunks_to_index, vectors)
                ],
            )
        except Exception as exc:
            logger.warning("Qdrant indexing after add-to-case failed: %s", exc)

    return {
        "added": True,
        "duplicate": False,
        "case_id": str(payload.case_id),
        "document_id": str(case_doc.id),
        "title": case_doc.title or case_doc.filename,
        "chunks_indexed": len(chunks_to_index),
    }


def _retrieve_bm25_passages(row: LibraryCatalogDocument, query: str, top_k: int) -> list[dict[str, Any]]:
    meta = dict(row.metadata_json or {})
    pages = meta.get("pages") or []
    chunks_payload: list[dict[str, Any]] = []
    if pages:
        for idx, p in enumerate(pages):
            txt = (p.get("text") or "").strip()
            if txt:
                chunks_payload.append({
                    "chunk_id": f"{row.doc_id}:p{p.get('page_number', idx + 1)}",
                    "document_id": row.doc_id,
                    "page_number": p.get("page_number", idx + 1),
                    "text": txt,
                })
    elif (row.full_text or "").strip():
        chunks_payload.append({
            "chunk_id": f"{row.doc_id}:p1",
            "document_id": row.doc_id,
            "page_number": 1,
            "text": row.full_text,
        })
    if not chunks_payload:
        return []
    bm25 = BilingualKeywordSearch(chunks=chunks_payload)
    return bm25.search(query, top_k=top_k)


async def _get_llm_for_library():
    from backend.rag.llm.llm_factory import LLMFactory

    llm = LLMFactory.create()
    if llm is None:
        raise RuntimeError("No LLM provider is configured.")
    return llm


def _extractive_legal_summary(title: str, full_text: str, meta: dict[str, Any], language: str) -> str:
    """Build a strictly verbatim extractive summary from retrieved judgment text when LLM synthesis times out."""
    import re

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", full_text) if len(p.strip()) > 40]
    head = "\n\n".join(paragraphs[:3])[:1800] if paragraphs else full_text[:1800]
    tail = paragraphs[-1][:900] if len(paragraphs) > 3 else ""
    provisions = [str(p) for p in (meta.get("provisions") or [])[:8] if str(p).strip()]
    header = "संक्षिप्त विधिक सारांश (मूल दस्तावेज़ से प्रत्यक्ष उद्धरण)" if language == "hi" else "Grounded Extractive Legal Summary (from Retrieved Text)"
    parts = [f"### {header}\n**CASE & CITATION**\n{title}"]
    if head:
        parts.append(f"**FACTS / EXCERPT**\n{head}")
    if tail:
        parts.append(f"**ORDER / CONCLUSION EXCERPT**\n{tail}")
    if provisions:
        parts.append("**KEY PROVISIONS CITED**\n" + ", ".join(provisions))
    return "\n\n".join(parts)


@router.post("/documents/{doc_id}/ask")
@limiter.limit("20/minute")
async def ask_about_document(
    request: Request,
    doc_id: str,
    payload: AskDocumentRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Answer a question grounded strictly in the retrieved legal document (Qdrant + BM25 + Neo4j + Gemini)."""
    row, upload = await _load_catalog_or_upload(doc_id, user, db)
    if row is None and upload is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    if row is not None:
        full_text = (row.full_text or "").strip()
        retrieval_status = row.retrieval_status
        title = row.title
        citation = row.citation_or_number or row.case_number
        source_url = row.resolved_document_url or row.original_url or row.source_url
    else:
        assert upload is not None
        full_text = (upload.full_text or "").strip()
        retrieval_status = "PARTIALLY_EXTRACTED" if (upload.processing_metadata or {}).get("truncated") else "VERIFIED"
        title = upload.title
        citation = upload.filename
        source_url = None
        row = LibraryCatalogDocument(
            doc_id=doc_id,
            title=title,
            category=upload.category,
            full_text=full_text,
            metadata_json={"pages": [{"page_number": 1, "text": full_text}]},
        )

    if retrieval_status in {"UNAVAILABLE", "FAILED", "DISCOVERED"} or len(full_text) < 80:
        return {
            "doc_id": doc_id,
            "grounded": False,
            "retrieval_status": retrieval_status,
            "answer": (
                "The full judgment/document text is unavailable for this source, so a grounded "
                "answer cannot be generated without guessing. Open the official source link directly."
            ),
            "citations": [],
            "graph_context": [],
        }

    qdrant_store, embedding_svc, _ = await _ensure_indexing_services(request)
    semantic_hits: list[dict[str, Any]] = []
    if qdrant_store is not None and embedding_svc is not None:
        try:
            q_vec = await asyncio.to_thread(embedding_svc.embed_query, payload.question)
            semantic_hits = await qdrant_store.search(
                query_vector=q_vec,
                top_k=payload.top_k,
                document_id=doc_id_to_qdrant_uuid(doc_id),
            )
        except Exception as exc:
            logger.debug("Qdrant per-doc search unavailable (%s); using BM25.", exc)

    bm25_hits = _retrieve_bm25_passages(row, payload.question, top_k=payload.top_k)

    # Fuse semantic + BM25 passages deduplicated by text prefix
    passages: list[dict[str, Any]] = []
    seen_txt: set[str] = set()
    for hit in [*semantic_hits, *bm25_hits]:
        txt = (hit.get("text") or "").strip()
        key = txt[:140].lower()
        if not txt or key in seen_txt:
            continue
        seen_txt.add(key)
        passages.append({
            "page_number": hit.get("page_number") or 1,
            "text": txt[:2400],
            "method": "qdrant_semantic" if hit in semantic_hits else "bm25_keyword",
        })
        if len(passages) >= payload.top_k:
            break

    if not passages:
        passages = [{"page_number": 1, "text": full_text[:3000], "method": "fallback_head"}]

    # Optional Neo4j graph context
    graph_context: list[str] = []
    try:
        from backend.knowledge_graph.global_corpus_graph import get_global_legal_corpus_graph
        graph = get_global_legal_corpus_graph()
        if graph is not None and hasattr(graph, "search_entities"):
            entities = await asyncio.to_thread(graph.search_entities, payload.question, 4)
            graph_context = [str(e) for e in (entities or [])][:4]
    except Exception:
        pass

    evidence_block = "\n\n".join(
        f"[Passage {i} | Page {p['page_number']} | {p['method']}]\n{p['text']}"
        for i, p in enumerate(passages, start=1)
    )
    partial_note = (
        "Note: This document was partially extracted; disclose any missing pages clearly.\n"
        if retrieval_status == "PARTIALLY_EXTRACTED"
        else ""
    )
    system_prompt = (
        "You are LegalCase AI. Answer the user's question strictly using the supplied passages "
        "from the retrieved legal document. For every claim, cite the exact page number like [Page X]. "
        "Quote or closely reference the supporting passage. Never fabricate holdings, dates, or citations. "
        f"Respond in {payload.language}."
    )
    user_prompt = (
        f"Document: {title}\nCitation: {citation or 'N/A'}\nSource URL: {source_url or 'N/A'}\n"
        f"{partial_note}"
        + (f"Graph context: {'; '.join(graph_context)}\n" if graph_context else "")
        + f"\nQuestion: {payload.question}\n\nRetrieved Passages:\n{evidence_block}"
    )

    try:
        llm = await _get_llm_for_library()
        answer = await asyncio.wait_for(
            llm.generate_with_messages(
                [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
                max_tokens=1400,
                temperature=0.1,
            ),
            timeout=45.0,
        )
    except Exception as exc:
        logger.warning("Library document Q&A LLM fallback triggered (%s); returning retrieved passages.", type(exc).__name__)
        answer = "\n\n".join(
            f"[Page {p['page_number']}]: {p['text'][:500]}"
            for p in passages[:4]
        )

    return {
        "doc_id": doc_id,
        "title": title,
        "citation": citation,
        "source_url": source_url,
        "grounded": True,
        "retrieval_status": retrieval_status,
        "answer": answer.strip(),
        "citations": [
            {
                "document": title,
                "doc_id": doc_id,
                "page_number": p["page_number"],
                "passage": p["text"][:600],
                "method": p["method"],
                "citation_link": source_url,
            }
            for p in passages
        ],
        "graph_context": graph_context,
    }


@router.post("/documents/{doc_id}/summarize")
@limiter.limit("15/minute")
async def summarize_library_document(
    request: Request,
    doc_id: str,
    payload: SummarizeDocumentRequest | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Generate a structured legal summary strictly from extracted full text."""
    row, upload = await _load_catalog_or_upload(doc_id, user, db)
    if row is None and upload is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    full_text = ((row.full_text if row else upload.full_text) or "").strip()
    title = row.title if row else upload.title
    retrieval_status = row.retrieval_status if row else "VERIFIED"
    if len(full_text) < 120:
        raise HTTPException(
            status_code=422,
            detail="Full document text is unavailable; cannot generate a judgment summary from a snippet.",
        )

    lang = payload.language if payload else "en"
    excerpt_for_summary = full_text[:12000]
    if len(full_text) > 12000:
        excerpt_for_summary += "\n\n[...middle omitted...]\n\n" + full_text[-2500:]

    meta = dict(row.metadata_json or {}) if row else {}
    try:
        llm = await _get_llm_for_library()
        summary = await asyncio.wait_for(
            llm.generate_with_messages(
                [
                    {
                        "role": "system",
                        "content": (
                            "Summarize the legal document faithfully with headings: "
                            "CASE & CITATION, FACTS, ISSUES, HOLDING / RATIO DECIDENDI, KEY PROVISIONS CITED. "
                            f"Use only facts present in the text. Write in {lang}."
                        ),
                    },
                    {"role": "user", "content": f"Title: {title}\n\nDocument Text:\n{excerpt_for_summary}"},
                ],
                max_tokens=1500,
                temperature=0.1,
            ),
            timeout=50.0,
        )
    except Exception as exc:
        logger.warning("Library document summary LLM fallback triggered (%s); returning extractive summary.", type(exc).__name__)
        summary = _extractive_legal_summary(title, full_text, meta, lang)
    return {
        "doc_id": doc_id,
        "title": title,
        "retrieval_status": retrieval_status,
        "summary": summary.strip(),
    }
