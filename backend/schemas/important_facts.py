"""Schemas for important facts extraction."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ImportantFact(BaseModel):
    """A single source-grounded fact with document offsets."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    quote: str = Field(min_length=1, max_length=10000)
    category: str = Field(default="other", max_length=50)
    importance: str = Field(default="medium", max_length=20)
    explanation: str = Field(default="Potentially relevant passage.", max_length=2000)
    start_char: int = Field(default=0, ge=0)
    end_char: int = Field(default=0, ge=0)
    line_start: int = Field(default=1, ge=1)
    line_end: int = Field(default=1, ge=1)


class ImportantFactsResponse(BaseModel):
    """Structured response returned for important facts extraction."""

    model_config = ConfigDict(extra="forbid")

    document_id: UUID | str
    language: str | None = None
    facts: list[ImportantFact] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    source_text_length: int = Field(default=0, ge=0)
    review_required: bool = True
