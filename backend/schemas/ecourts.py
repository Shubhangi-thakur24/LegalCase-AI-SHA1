"""Request and response schemas for the court register API."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_QUERY_LENGTH = 500
MAX_PAGE_SIZE = 50
DEFAULT_PAGE_SIZE = 5


class ECourtsSearchRequest(BaseModel):
    """A validated request for a live court register search."""

    model_config = ConfigDict(extra="forbid")

    query: Optional[str] = Field(default=None, max_length=MAX_QUERY_LENGTH)
    case_id: Optional[UUID] = None
    page_size: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)
    page_number: int = Field(default=1, ge=1)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None

        value = value.strip()

        return value or None


class ECourtsCaseResponse(BaseModel):
    """One normalized court record."""

    model_config = ConfigDict(extra="forbid")

    provider_rank: int
    cnr: Optional[str] = None
    id: Optional[str] = None
    case_type: Optional[str] = None
    case_status: Optional[str] = None
    filing_number: Optional[str] = None
    filing_date: Optional[str] = None
    registration_number: Optional[str] = None
    registration_date: Optional[str] = None
    next_hearing_date: Optional[str] = None
    decision_date: Optional[str] = None
    first_hearing_date: Optional[str] = None
    last_hearing_date: Optional[str] = None
    judges: List[str] = Field(default_factory=list)
    petitioners: List[str] = Field(default_factory=list)
    petitioner_advocates: List[str] = Field(default_factory=list)
    respondents: List[str] = Field(default_factory=list)
    respondent_advocates: List[str] = Field(default_factory=list)
    acts_and_sections: List[str] = Field(default_factory=list)
    court_code: Optional[str] = None
    court_name: Optional[str] = None
    judicial_section: Optional[str] = None
    case_category: Optional[str] = None
    bench_type: Optional[str] = None
    state_code: Optional[str] = None
    district_code: Optional[str] = None
    ai_keywords: List[str] = Field(default_factory=list)
    has_orders: bool = False
    has_judgments: bool = False
    order_count: int = 0
    interim_order_count: int = 0
    judgment_count: int = 0
    hearing_count: int = 0
    filing_year: Optional[int] = None
    decision_year: Optional[int] = None
    source_provider: str = "ecourtsindia"
    retrieved_at: Optional[str] = None
    validation_warnings: List[str] = Field(default_factory=list)
    full_text_retrieved: bool = False


class ECourtsEvidenceResponse(BaseModel):
    """One evidence item produced from a court record."""

    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    source_ref: str
    passage_text: str
    retrieval_method: str
    retrieval_rank: Optional[int] = None
    verification_status: str = "unverified"
    case_id: Optional[str] = None
    provenance: Dict[str, Any] = Field(default_factory=dict)


class ECourtsSearchResponse(BaseModel):
    """The result of a live court register search."""

    model_config = ConfigDict(extra="forbid")

    query: str
    provider: str = "ecourtsindia"
    page_size: int
    page_number: int
    total_results: Optional[int] = None
    total_pages: Optional[int] = None
    has_more: bool = False
    case_count: int = 0
    metadata_only_count: int = 0
    text_available_count: int = 0
    full_text_retrieved: bool = False
    text_availability_note: str = ""
    retrieval_timestamp: Optional[str] = None
    cases: List[ECourtsCaseResponse] = Field(default_factory=list)
    evidence: List[ECourtsEvidenceResponse] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class ECourtsStatusResponse(BaseModel):
    """The availability of the court register provider."""

    model_config = ConfigDict(extra="forbid")

    provider: str = "ecourtsindia"
    enabled: bool = False
    configured: bool = False
    available: bool = False
    host: str = ""
    max_page_size: int = 10
    verified_endpoints: List[str] = Field(default_factory=list)
    note: str = ""


__all__ = [
    "ECourtsCaseResponse",
    "ECourtsEvidenceResponse",
    "ECourtsSearchRequest",
    "ECourtsSearchResponse",
    "ECourtsStatusResponse",
]