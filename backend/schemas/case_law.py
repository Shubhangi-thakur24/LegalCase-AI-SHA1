"""Schemas for advanced case-law discovery and judgment retrieval."""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field


class CaseLawSearchRequest(BaseModel):
    """Validated parameters for advanced case-law discovery."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    query: Optional[str] = Field(default="", max_length=500, description="Keywords or general search text")
    case_name: Optional[str] = Field(default=None, max_length=300, description="Name of the case (e.g. Kesavananda Bharati)")
    citation: Optional[str] = Field(default=None, max_length=150, description="Official law report citation (e.g. (2022) 10 SCC 51)")
    court: Optional[str] = Field(default=None, max_length=150, description="Court name (e.g. Supreme Court of India)")
    judge: Optional[str] = Field(default=None, max_length=200, description="Judge or bench composition")
    date_from: Optional[str] = Field(default=None, max_length=20, description="ISO start date (YYYY-MM-DD) or year")
    date_to: Optional[str] = Field(default=None, max_length=20, description="ISO end date (YYYY-MM-DD) or year")
    year: Optional[int] = Field(default=None, ge=1850, le=2100, description="Year of judgment")
    legal_provision: Optional[str] = Field(default=None, max_length=200, description="Act, Section or Article (e.g. Section 482 CrPC)")
    parties: Optional[str] = Field(default=None, max_length=300, description="Petitioner or respondent names")
    subject: Optional[str] = Field(default=None, max_length=150, description="Subject area / category (e.g. Constitutional Law)")
    keywords: Optional[str] = Field(default=None, max_length=500, description="Keywords matching ratio or facts")
    language: Optional[str] = Field(default="en", max_length=10)
    sort_by: str = Field(default="relevance", description="Sorting order: relevance, date_desc, date_asc, title_asc")
    page: int = Field(default=1, ge=1, le=200, description="1-based page number")
    page_size: int = Field(default=10, ge=1, le=100, description="Results per page")


class CaseLawRecord(BaseModel):
    """A complete available judgment record with provenance and original document link."""

    model_config = ConfigDict(extra="ignore")

    id: str
    source_id: str
    source_document_id: str
    title: str
    citation: Optional[str] = None
    court: Optional[str] = None
    judge: Optional[str] = None
    date: Optional[str] = None
    year: Optional[int] = None
    legal_provisions: list[str] = Field(default_factory=list)
    parties: Optional[str] = None
    subject: Optional[str] = None
    ratio: Optional[str] = None
    excerpt: Optional[str] = None
    legal_status: str = "UPHELD"
    score: float = Field(default=1.0, ge=0.0, le=1.0)
    source_url: Optional[str] = None
    source: str = "Supreme Court of India"
    permits_import: bool = True


class CaseLawSearchResponse(BaseModel):
    """The paginated result of advanced case-law discovery."""

    model_config = ConfigDict(extra="ignore")

    query: str
    page: int
    page_size: int
    total_results: int
    total_pages: int
    has_more: bool
    results: list[CaseLawRecord] = Field(default_factory=list)
    applied_filters: dict[str, Any] = Field(default_factory=dict)
    sort_by: str = "relevance"
    warnings: list[str] = Field(default_factory=list)
