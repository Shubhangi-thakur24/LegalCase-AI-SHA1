from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field


class PageExtraction(BaseModel):
    page_no: int
    original_text: str
    parallel_translation: str = ""
    detected_language: str = Field(default="en", description="'hi', 'en', or 'bilingual'")
    ocr_confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    unclear_spans: List[str] = Field(default_factory=list)


class DocumentIntelligenceOutput(BaseModel):
    document_id: str
    filename: str
    primary_language: str
    total_pages: int
    pages: List[PageExtraction]
    full_original_text: str
    full_parallel_text: str
    average_ocr_confidence: float
    requires_human_review: bool = False