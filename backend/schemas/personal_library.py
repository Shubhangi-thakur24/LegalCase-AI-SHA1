from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

HighlightColor = Literal["yellow", "green", "blue", "pink", "orange"]



# --- Highlight Anchor Schemas (W3C Web Annotation based) ---
class TextQuoteSelector(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["TextQuoteSelector"] = "TextQuoteSelector"
    exact: str = Field(min_length=1, description="The selected text")
    prefix: Optional[str] = Field(default=None, max_length=200, description="Context before selection")
    suffix: Optional[str] = Field(default=None, max_length=200, description="Context after selection")


class TextPositionSelector(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["TextPositionSelector"] = "TextPositionSelector"
    start: int = Field(ge=0, description="Character offset from document start")
    end: int = Field(ge=0, description="Character offset from document start")


class EpubCfiSelector(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["EpubCfiSelector"] = "EpubCfiSelector"
    cfi: str = Field(min_length=1, description="EPUB CFI string")


SelectorSchema = TextQuoteSelector | TextPositionSelector | EpubCfiSelector


class BaseAnchor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["text", "pdf", "epub"]
    document_version: str = Field(min_length=32, max_length=64, description="SHA-256 hash of document content")
    created_at: datetime
    selector: SelectorSchema
    context_before: str = Field(default="", max_length=200)
    context_after: str = Field(default="", max_length=200)


class TextAnchor(BaseAnchor):
    type: Literal["text"] = "text"


class PdfAnchor(BaseAnchor):
    type: Literal["pdf"] = "pdf"
    page: int = Field(ge=1, description="1-indexed PDF page number")
    bbox: Optional[List[float]] = Field(default=None, min_length=4, max_length=4, description="[x0, y0, x1, y1] in PDF points")


class EpubAnchor(BaseAnchor):
    type: Literal["epub"] = "epub"
    spine_index: int = Field(ge=0, description="EPUB spine index")


AnchorSchema = TextAnchor | PdfAnchor | EpubAnchor



# --- Bookmarks ---
class BookmarkCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(min_length=1, max_length=255)
    title: str = Field(default="", max_length=500)
    citation: Optional[str] = Field(default=None, max_length=500)
    category: Optional[str] = Field(default=None, max_length=100)
    court: Optional[str] = Field(default=None, max_length=200)
    notes: Optional[str] = None


class BookmarkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    doc_id: str
    title: str
    citation: Optional[str] = None
    category: Optional[str] = None
    court: Optional[str] = None
    notes: Optional[str] = None
    saved_at: datetime
    last_synced_at: datetime | None = None


# --- Highlights ---
class HighlightCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(min_length=1, max_length=255)
    color: HighlightColor = "yellow"
    selected_text: str = Field(min_length=1)
    anchor: Optional[AnchorSchema | Dict[str, Any] | str] = None
    page: Optional[int] = None
    paragraph: Optional[int] = None


class HighlightUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    color: Optional[HighlightColor] = None
    anchor: Optional[AnchorSchema | Dict[str, Any] | str] = None


class HighlightResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    doc_id: str
    color: str
    selected_text: str
    anchor: Optional[AnchorSchema | Dict[str, Any] | str] = None
    page: Optional[int] = None
    paragraph: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    last_synced_at: datetime | None = None


# --- Notes ---
class NoteCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)
    highlight_id: Optional[uuid.UUID] = None
    title: Optional[str] = Field(default=None, max_length=255)
    selected_text: Optional[str] = None
    tags: Optional[List[str]] = None
    page: Optional[int] = None
    paragraph: Optional[int] = None


class NoteUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, max_length=255)
    content: Optional[str] = Field(default=None, min_length=1)
    tags: Optional[List[str]] = None


class NoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    doc_id: str
    highlight_id: Optional[uuid.UUID] = None
    title: Optional[str] = None
    content: str
    selected_text: Optional[str] = None
    tags: Optional[List[str]] = None
    page: Optional[int] = None
    paragraph: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    last_synced_at: datetime | None = None


# --- Collections / Dossiers ---
class CollectionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    matter_type: Optional[str] = Field(default=None, max_length=100)
    doc_ids: Optional[List[str]] = None


class CollectionUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    matter_type: Optional[str] = Field(default=None, max_length=100)
    doc_ids: Optional[List[str]] = None


class CollectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    description: Optional[str] = None
    matter_type: Optional[str] = None
    doc_ids: Optional[List[str]] = None
    created_at: datetime
    last_synced_at: datetime | None = None


# --- Reading Progress ---
class ReadingProgressUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(min_length=1, max_length=255)
    page: Optional[int] = None
    paragraph: Optional[int] = None
    progress: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class ReadingProgressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    doc_id: str
    page: Optional[int] = None
    paragraph: Optional[int] = None
    progress: Optional[float] = None
    updated_at: datetime
    last_synced_at: datetime | None = None


# --- Reading History ---
class ReadingHistoryItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(min_length=1, max_length=255)
    title: str = Field(default="", max_length=500)
    citation: Optional[str] = Field(default=None, max_length=500)


class ReadingHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    doc_id: str
    title: str
    citation: Optional[str] = None
    viewed_at: datetime
    last_synced_at: datetime | None = None

# --- Sync Schemas ---
class SyncBookmarkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    doc_id: str = Field(min_length=1, max_length=255)
    title: str = Field(default="", max_length=500)
    citation: Optional[str] = Field(default=None, max_length=500)
    category: Optional[str] = Field(default=None, max_length=100)
    court: Optional[str] = Field(default=None, max_length=200)
    notes: Optional[str] = None
    saved_at: datetime
    last_synced_at: Optional[datetime] = None


class SyncHighlightRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: uuid.UUID
    doc_id: str = Field(min_length=1, max_length=255)
    color: str = Field(default="yellow", max_length=20)
    selected_text: str = Field(min_length=1)
    anchor: Optional[AnchorSchema] = None
    page: Optional[int] = None
    paragraph: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    last_synced_at: Optional[datetime] = None


class SyncNoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: uuid.UUID
    doc_id: str = Field(min_length=1, max_length=255)
    highlight_id: Optional[uuid.UUID] = None
    title: Optional[str] = Field(default=None, max_length=255)
    content: str = Field(min_length=1)
    selected_text: Optional[str] = None
    tags: Optional[List[str]] = None
    page: Optional[int] = None
    paragraph: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    last_synced_at: Optional[datetime] = None


class SyncCollectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: uuid.UUID
    title: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    matter_type: Optional[str] = Field(default=None, max_length=100)
    doc_ids: Optional[List[str]] = None
    created_at: datetime
    last_synced_at: Optional[datetime] = None


class SyncBookmarkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    doc_id: str = Field(min_length=1, max_length=255)
    title: str = Field(default="", max_length=500)
    citation: Optional[str] = Field(default=None, max_length=500)
    category: Optional[str] = Field(default=None, max_length=100)
    court: Optional[str] = Field(default=None, max_length=200)
    notes: Optional[str] = None
    saved_at: datetime
    last_synced_at: Optional[datetime] = None


class SyncProgressRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    doc_id: str = Field(min_length=1, max_length=255)
    page: Optional[int] = None
    paragraph: Optional[int] = None
    progress: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    updated_at: datetime
    last_synced_at: Optional[datetime] = None


class SyncHistoryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: uuid.UUID
    doc_id: str = Field(min_length=1, max_length=255)
    title: str = Field(default="", max_length=500)
    citation: Optional[str] = Field(default=None, max_length=500)
    viewed_at: datetime
    last_synced_at: Optional[datetime] = None


class LibrarySyncResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    bookmarks: List[BookmarkResponse] = Field(default_factory=list)
    highlights: List[HighlightResponse] = Field(default_factory=list)
    notes: List[NoteResponse] = Field(default_factory=list)
    collections: List[CollectionResponse] = Field(default_factory=list)
    progress: List[ReadingProgressResponse] = Field(default_factory=list)
    history: List[ReadingHistoryResponse] = Field(default_factory=list)
    etag: str
    server_time: str

class HighlightVerifyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    match: bool
    document_changed: bool
    suggested_anchor: Optional[dict[str, Any]] = None
    error: Optional[str] = None

