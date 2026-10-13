
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    id: UUID
    case_id: UUID
    uploaded_by: UUID
    filename: str
    mime_type: str
    file_size: int
    document_type: str | None
    language: str | None
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
