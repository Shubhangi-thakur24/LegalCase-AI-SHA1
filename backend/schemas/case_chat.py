
from typing import List, Optional

from pydantic import BaseModel, Field, ConfigDict


class CaseChatRequest(BaseModel):
    """Request schema for asking questions about a legal case."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(
        ...,
        min_length=1,
        max_length=10000,
        description="Question asked about the case",
    )

    language: str = Field(
        default="en",
        description="Preferred response language: en or hi",
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum number of evidence chunks to retrieve",
    )


class CaseChatCitation(BaseModel):
    """Evidence citation returned with a case-chat answer."""

    source_ref: Optional[str] = None
    document_id: Optional[str] = None
    filename: Optional[str] = None

    page_number: Optional[int] = None
    paragraph_index: Optional[int] = None

    quote: str = ""

    score: Optional[float] = None

    start_char: Optional[int] = None
    end_char: Optional[int] = None

    line_start: Optional[int] = None
    line_end: Optional[int] = None


class CaseChatResponse(BaseModel):
    """Response schema for case-specific legal question answering."""

    query: str
    answer: str

    citations: List[CaseChatCitation] = Field(default_factory=list)

    evidence_found: bool = False
    warnings: List[str] = Field(default_factory=list)