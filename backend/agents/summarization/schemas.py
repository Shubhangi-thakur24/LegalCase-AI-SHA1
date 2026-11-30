from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class SummarySection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section_id: str
    heading: str
    content: str
    source_references: list[str] = Field(default_factory=list)
    uncertainty_notes: list[str] = Field(default_factory=list)


class LegalSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: Optional[str] = None
    summary_type: str
    output_language: str
    detail_level: str
    title: Optional[str] = None
    overview: str
    sections: list[SummarySection] = Field(default_factory=list)
    key_points: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    generation_metadata: dict[str, Any] = Field(default_factory=dict)
