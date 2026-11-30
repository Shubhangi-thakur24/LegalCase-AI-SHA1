from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DocumentResponse(BaseModel):
    """Normalized document response supporting both ORM models and serialized client payloads."""

    model_config = ConfigDict(extra="ignore", from_attributes=True)

    id: UUID | str
    case_id: UUID | str
    uploaded_by: UUID | str | None = None
    filename: str | None = None
    name: str | None = None
    mime_type: str | None = None
    type: str | None = None
    document_type: str | None = None
    file_size: int | None = None
    size_bytes: int | None = None
    language: str | None = None
    status: str
    verification_status: str | None = None
    full_text_status: str | None = None
    content_hash: str | None = None
    last_verified_at: datetime | None = None
    pages: int | None = None
    created_at: datetime | None = None
    uploaded_at: datetime | None = None
    processed_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
