"""API schemas for the unified legal document search workspace.

All search is case-scoped and authorized through ``get_authorized_case``.
Modes map to real backend paths: AI/hybrid retrieval, keyword/BM25,
PostgreSQL metadata filtering (advanced), and honest text-pattern search
for citations and act/section provisions where no dedicated index exists.
"""

from datetime import date
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SearchMode(str, Enum):
    AI = "ai"
    KEYWORD = "keyword"
    ADVANCED = "advanced"
    CITATION = "citation"
    ACT_SECTION = "act_section"


class SearchRequest(BaseModel):
    """Validated HTTP request for a legal document search."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    mode: SearchMode = Field(
        default=SearchMode.AI,
        description="Search mode: ai, keyword, advanced, citation, act_section.",
    )
    query: str = Field(
        min_length=1,
        max_length=4000,
        description="Search query.",
    )
    language: str = Field(
        default="en",
        max_length=20,
        description="Preferred language: en, hi or hinglish.",
    )
    top_k: int = Field(
        default=10,
        ge=1,
        le=50,
        description="Maximum number of results to return.",
    )
    case_id: Optional[UUID | str] = Field(
        default=None,
        description="Case to scope the search to. Required when the mode is case-scoped.",
    )
    document_ids: List[UUID | str] = Field(
        default_factory=list,
        max_length=50,
        description="Authorized document ids to restrict the search to.",
    )
    filters: Dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Advanced-mode metadata filters. Only fields the corpus carries "
            "are applied; unsupported keys are reported as unsupported."
        ),
    )

    @field_validator("query")
    @classmethod
    def _validate_non_empty_query(cls, query: str) -> str:
        if not query or not query.strip():
            raise ValueError("Query cannot be empty or whitespace only.")
        return query.strip()

    @field_validator("filters")
    @classmethod
    def _validate_filter_dates(cls, filters: Dict[str, Any]) -> Dict[str, Any]:
        for key in ("filing_date_from", "filing_date_to", "date_from", "date_to"):
            val = filters.get(key)
            if val is not None and not isinstance(val, date):
                try:
                    date.fromisoformat(str(val))
                except (ValueError, TypeError):
                    raise ValueError(f"Filter '{key}' must be a valid ISO date string (YYYY-MM-DD).")
        return filters


class SearchResultSource(BaseModel):
    """One search result with provenance."""

    model_config = ConfigDict(extra="forbid")

    id: str
    document_id: Optional[str] = None
    document_name: Optional[str] = None
    filename: Optional[str] = None
    case_id: Optional[str] = None
    case_title: Optional[str] = None
    court: Optional[str] = None
    judgment_date: Optional[str] = None
    citation: Optional[str] = None
    document_type: Optional[str] = None
    language: Optional[str] = None
    page_number: Optional[int] = None
    paragraph_index: Optional[int] = None
    excerpt: str = ""
    score: Optional[float] = None
    rank: Optional[int] = None
    retrieval_method: Optional[str] = None
    match_terms: List[str] = Field(default_factory=list)
    relevance_explanation: Optional[str] = None


# ---------------------------------------------------------------------
# Capability disclosure for honest search-mode reporting.
# ---------------------------------------------------------------------

class SearchCapability(BaseModel):
    """Honest disclosure of how one search mode is implemented.

    ``native`` means the mode is backed by a real index/query path.
    ``text_pattern_fallback`` means no dedicated index exists and the mode
    falls back to case-insensitive text matching over indexed document text.
    """

    model_config = ConfigDict(extra="forbid")

    mode: str
    supported: bool = True
    implementation: str  # "native" | "text_pattern_fallback"
    data_source_required: Optional[str] = None
    licensing_note: Optional[str] = None
    warning: Optional[str] = None


class SearchResponse(BaseModel):
    """The result of a legal document search."""

    model_config = ConfigDict(extra="forbid")

    query: str
    mode: str
    language: str
    case_id: Optional[str] = None
    total: int = 0
    results: List[SearchResultSource] = Field(default_factory=list)
    unsupported_filters: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    retrieval: Dict[str, Any] = Field(default_factory=dict)
    capabilities: List[SearchCapability] = Field(default_factory=list)


__all__ = [
    "SearchMode",
    "SearchRequest",
    "SearchResponse",
    "SearchResultSource",
    "SearchCapability",
]
