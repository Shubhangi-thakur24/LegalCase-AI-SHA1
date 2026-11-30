from __future__ import annotations

from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class HighlightCategory(str, Enum):
    MATERIAL_FACT = "MATERIAL_FACT"
    RATIO_DECIDENDI = "RATIO_DECIDENDI"
    ADMISSION_OR_CONTRADICTION = "ADMISSION_OR_CONTRADICTION"
    PROCEDURAL_LAPSE = "PROCEDURAL_LAPSE"
    ISSUE_FRAMED = "ISSUE_FRAMED"


COLOR_MAP = {
    HighlightCategory.MATERIAL_FACT: "#FEF08A",
    HighlightCategory.RATIO_DECIDENDI: "#BBF7D0",
    HighlightCategory.ADMISSION_OR_CONTRADICTION: "#FECACA",
    HighlightCategory.PROCEDURAL_LAPSE: "#FED7AA",
    HighlightCategory.ISSUE_FRAMED: "#BFDBFE",
}


class FactHighlightSpan(BaseModel):
    highlight_id: str
    category: HighlightCategory
    color_hex: str
    page_no: int = 1
    char_start: int
    char_end: int
    exact_quote: str
    why_it_matters: str
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    linked_statute_or_node: Optional[str] = None


class FactHighlightOutput(BaseModel):
    document_id: str
    total_highlights: int
    highlights: List[FactHighlightSpan] = Field(default_factory=list)