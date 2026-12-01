"""Personal library API: user highlights, notes, bookmarks, and collections."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.dependencies import get_current_user
from backend.core.rate_limit import limiter
from backend.database.models import User
from backend.database.models.library_upload import LibraryUpload
from backend.database.models.personal_library import (
    LibraryBookmark,
    LibraryCollection,
    LibraryHighlight,
    LibraryNote,
    ReadingProgress,
)
from backend.database.session import get_db
from backend.documents.processor import process_document
from backend.documents.storage import (
    cleanup_decrypted_path,
    delete_document_storage,
    get_document_local_path,
    store_upload,
)
from backend.documents.validator import validate_upload_file

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/library", tags=["Personal Library"])
UPLOAD_CATEGORIES = {"research_paper", "book", "case"}


def _upload_summary(item: LibraryUpload) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "doc_id": f"user-upload:{item.id}",
        "title": item.title,
        "category": item.category,
        "filename": item.filename,
        "mime_type": item.mime_type,
        "file_size": item.file_size,
        "page_count": item.page_count,
        "truncated": bool((item.processing_metadata or {}).get("truncated")),
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "excerpt": item.full_text[:500],
    }


@router.get("/uploads")
async def list_library_uploads(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    items = (await db.execute(
        select(
            LibraryUpload.id,
            LibraryUpload.title,
            LibraryUpload.category,
            LibraryUpload.filename,
            LibraryUpload.mime_type,
            LibraryUpload.file_size,
            LibraryUpload.page_count,
            LibraryUpload.created_at,
            func.substr(LibraryUpload.full_text, 1, 500).label("excerpt"),
            LibraryUpload.processing_metadata,
        )
        .where(LibraryUpload.user_id == user.id)
        .order_by(desc(LibraryUpload.created_at))
    )).all()
    return [
        {
            "id": str(item.id),
            "doc_id": f"user-upload:{item.id}",
            "title": item.title,
            "category": item.category,
            "filename": item.filename,
            "mime_type": item.mime_type,
            "file_size": item.file_size,
            "page_count": item.page_count,
            "created_at": item.created_at.isoformat() if item.created_at else None,
            "excerpt": item.excerpt,
            "truncated": bool((item.processing_metadata or {}).get("truncated")),
        }
        for item in items
    ]


@router.post("/uploads", status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def upload_library_document(
    request: Request,
    file: UploadFile = File(...),
    category: str = Form("research_paper"),
    title: str | None = Form(None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    if category not in UPLOAD_CATEGORIES:
        raise HTTPException(status_code=422, detail="Choose a research paper, book, or case.")

    validated_info = await validate_upload_file(file)
    if validated_info[0] not in {".pdf", ".docx", ".txt"}:
        raise HTTPException(status_code=415, detail="My Library accepts PDF, DOCX, and TXT files.")
    stored = await store_upload(file, validated_info=validated_info)
    decrypted_path = None
    try:
        decrypted_path = get_document_local_path(stored.storage_path)
        extracted = await asyncio.to_thread(
            process_document,
            decrypted_path,
            "eng+hin",
            200,
            get_settings().max_document_pages,
        )
        if not extracted.text.strip():
            raise ValueError("No readable text was found in this file.")
        clean_text = extracted.text.replace("\x00", "")
        raw_metadata = extracted.metadata or {}
        clean_metadata = json.loads(json.dumps(raw_metadata, default=str).replace("\\u0000", ""))
        display_title = (
            (title or "").strip()
            or str(clean_metadata.get("title") or "").strip()
            or stored.original_filename.rsplit(".", 1)[0]
        ).replace("\x00", "")
        item = LibraryUpload(
            user_id=user.id,
            title=display_title[:500] or "Untitled Document",
            category=category,
            filename=stored.original_filename.replace("\x00", "")[:255],
            mime_type=(stored.content_type or "application/octet-stream")[:100],
            file_size=stored.size_bytes,
            storage_path=str(stored.storage_path)[:1000],
            full_text=clean_text,
            page_count=extracted.page_count,
            processing_metadata={
                "extraction_method": extracted.extraction_method,
                "truncated": extracted.truncated,
                "metadata": clean_metadata,
            },
        )
        db.add(item)
        await db.commit()
        await db.refresh(item)
        return _upload_summary(item)
    except ValueError as exc:
        await db.rollback()
        try:
            delete_document_storage(stored.storage_path)
        except Exception:
            logger.exception("Could not clean up a rejected My Library upload.")
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except Exception:
        await db.rollback()
        try:
            delete_document_storage(stored.storage_path)
        except Exception:
            logger.exception("Could not clean up a failed My Library upload.")
        logger.exception("My Library upload processing failed.")
        raise HTTPException(status_code=500, detail="The document could not be added to My Library.") from None
    finally:
        if decrypted_path is not None:
            cleanup_decrypted_path(decrypted_path)


@router.get("/uploads/{upload_id}")
async def get_library_upload(
    upload_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    item = await db.scalar(select(LibraryUpload).where(
        LibraryUpload.id == upload_id,
        LibraryUpload.user_id == user.id,
    ))
    if item is None:
        raise HTTPException(status_code=404, detail="Library document not found.")
    return {
        **_upload_summary(item),
        "full_text": item.full_text,
        "completeness_status": (
            "PARTIAL_TEXT" if (item.processing_metadata or {}).get("truncated") else "COMPLETE_FULL_TEXT"
        ),
        "verification_status": "USER_UPLOADED",
        "metadata": item.processing_metadata or {},
    }


# Pydantic Request Schemas
class CreateHighlightRequest(BaseModel):
    doc_id: str
    color: str = "yellow"
    selected_text: str
    anchor: Optional[dict] = None
    page: Optional[int] = None
    paragraph: Optional[int] = None


class CreateNoteRequest(BaseModel):
    doc_id: str
    highlight_id: Optional[str] = None
    title: Optional[str] = None
    content: str
    selected_text: Optional[str] = None
    tags: Optional[List[str]] = None
    page: Optional[int] = None
    paragraph: Optional[int] = None


class CreateBookmarkRequest(BaseModel):
    doc_id: str
    title: str
    citation: Optional[str] = None
    category: Optional[str] = None
    court: Optional[str] = None
    notes: Optional[str] = None


# Highlight Endpoints
@router.get("/highlights")
async def list_highlights(
    doc_id: Optional[str] = Query(None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[dict[str, Any]]:
    stmt = select(LibraryHighlight).where(LibraryHighlight.user_id == user.id)
    if doc_id:
        stmt = stmt.where(LibraryHighlight.doc_id == doc_id)
    stmt = stmt.order_by(desc(LibraryHighlight.created_at))
    results = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(h.id),
            "doc_id": h.doc_id,
            "color": h.color,
            "selected_text": h.selected_text,
            "anchor": h.anchor,
            "page": h.page,
            "paragraph": h.paragraph,
            "created_at": h.created_at.isoformat() if h.created_at else None,
        }
        for h in results
    ]


@router.post("/highlights", status_code=status.HTTP_201_CREATED)
async def create_highlight(
    payload: CreateHighlightRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    highlight = LibraryHighlight(
        user_id=user.id,
        doc_id=payload.doc_id,
        color=payload.color,
        selected_text=payload.selected_text,
        anchor=payload.anchor,
        page=payload.page,
        paragraph=payload.paragraph,
    )
    db.add(highlight)
    await db.commit()
    await db.refresh(highlight)
    return {
        "id": str(highlight.id),
        "doc_id": highlight.doc_id,
        "color": highlight.color,
        "selected_text": highlight.selected_text,
        "anchor": highlight.anchor,
        "page": highlight.page,
        "paragraph": highlight.paragraph,
        "created_at": highlight.created_at.isoformat() if highlight.created_at else None,
    }


# Note Endpoints
@router.get("/notes")
async def list_notes(
    doc_id: Optional[str] = Query(None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[dict[str, Any]]:
    stmt = select(LibraryNote).where(LibraryNote.user_id == user.id)
    if doc_id:
        stmt = stmt.where(LibraryNote.doc_id == doc_id)
    stmt = stmt.order_by(desc(LibraryNote.created_at))
    results = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(n.id),
            "doc_id": n.doc_id,
            "highlight_id": str(n.highlight_id) if n.highlight_id else None,
            "title": n.title,
            "content": n.content,
            "selected_text": n.selected_text,
            "tags": n.tags,
            "page": n.page,
            "paragraph": n.paragraph,
            "created_at": n.created_at.isoformat() if n.created_at else None,
            "updated_at": n.updated_at.isoformat() if n.updated_at else None,
        }
        for n in results
    ]


@router.post("/notes", status_code=status.HTTP_201_CREATED)
async def create_note(
    payload: CreateNoteRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    highlight_uuid = None
    if payload.highlight_id:
        try:
            highlight_uuid = uuid.UUID(payload.highlight_id)
        except ValueError:
            pass

    note = LibraryNote(
        user_id=user.id,
        doc_id=payload.doc_id,
        highlight_id=highlight_uuid,
        title=payload.title,
        content=payload.content,
        selected_text=payload.selected_text,
        tags=payload.tags,
        page=payload.page,
        paragraph=payload.paragraph,
    )
    db.add(note)
    await db.commit()
    await db.refresh(note)
    return {
        "id": str(note.id),
        "doc_id": note.doc_id,
        "highlight_id": str(note.highlight_id) if note.highlight_id else None,
        "title": note.title,
        "content": note.content,
        "selected_text": note.selected_text,
        "tags": note.tags,
        "page": note.page,
        "paragraph": note.paragraph,
        "created_at": note.created_at.isoformat() if note.created_at else None,
        "updated_at": note.updated_at.isoformat() if note.updated_at else None,
    }


# Bookmark Endpoints
@router.get("/bookmarks")
async def list_bookmarks(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[dict[str, Any]]:
    stmt = select(LibraryBookmark).where(LibraryBookmark.user_id == user.id).order_by(desc(LibraryBookmark.saved_at))
    results = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": str(b.id),
            "doc_id": b.doc_id,
            "title": b.title,
            "citation": b.citation,
            "category": b.category,
            "court": b.court,
            "notes": b.notes,
            "saved_at": b.saved_at.isoformat() if b.saved_at else None,
        }
        for b in results
    ]


@router.post("/bookmarks", status_code=status.HTTP_201_CREATED)
async def create_bookmark(
    payload: CreateBookmarkRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    bookmark = LibraryBookmark(
        user_id=user.id,
        doc_id=payload.doc_id,
        title=payload.title,
        citation=payload.citation,
        category=payload.category,
        court=payload.court,
        notes=payload.notes,
    )
    db.add(bookmark)
    await db.commit()
    await db.refresh(bookmark)
    return {
        "id": str(bookmark.id),
        "doc_id": bookmark.doc_id,
        "title": bookmark.title,
        "citation": bookmark.citation,
        "category": bookmark.category,
        "court": bookmark.court,
        "notes": bookmark.notes,
        "saved_at": bookmark.saved_at.isoformat() if bookmark.saved_at else None,
    }
