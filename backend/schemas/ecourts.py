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

    court: Optional[str] = Field(default=None, max_length=200)
    document_type: Optional[str] = Field(default=None, max_length=100)
    jurisdiction: Optional[str] = Field(default=None, max_length=200)
    date_from: Optional[str] = Field(default=None, max_length=50)
    date_to: Optional[str] = Field(default=None, max_length=50)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None

        value = value.strip()

        return value or None

    @field_validator(
        "court", "document_type", "jurisdiction"
    )
    @classmethod
    def validate_filter(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None

        value = value.strip()

        return value or None

    @field_validator("date_from", "date_to")
    @classmethod
    def validate_date_filter(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None

        value = value.strip()
        if not value:
            return None

        from datetime import date
        try:
            date.fromisoformat(value)
        except (ValueError, TypeError):
            raise ValueError("Dates must be in valid ISO format (YYYY-MM-DD).")

        return value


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
    relevance_score: float = 0.0
    register_rank: int = 1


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
    records_returned_by_register: int = 0
    applied_filters: List[str] = Field(default_factory=list)
    supported_filters: List[str] = Field(default_factory=list)
    ranking: str = ""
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


class ECourtsCauseListBatchRequest(BaseModel):
    """A request to check cause list listings for a batch of cases."""

    model_config = ConfigDict(extra="forbid")

    cnrs: List[str] = Field(min_length=1, max_length=100)

    @field_validator("cnrs")
    @classmethod
    def _validate_cnrs(cls, value: List[str]) -> List[str]:
        cleaned = [c.strip() for c in value if isinstance(c, str) and c.strip()]

        if not cleaned:
            raise ValueError("At least one court reference number is required.")

        return cleaned


class ECourtsBulkRefreshRequest(BaseModel):
    """A request to re-harvest a batch of cases from the court servers."""

    model_config = ConfigDict(extra="forbid")

    cnrs: List[str] = Field(min_length=2, max_length=50)

    @field_validator("cnrs")
    @classmethod
    def _validate_cnrs(cls, value: List[str]) -> List[str]:
        cleaned = [c.strip() for c in value if isinstance(c, str) and c.strip()]

        if not 2 <= len(cleaned) <= 50:
            raise ValueError("Expected between 2 and 50 court reference numbers.")

        return cleaned


class ECourtsLegalCheckRequest(BaseModel):
    """A request to screen a party for litigation across jurisdictions."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    address: Optional[str] = Field(default=None, max_length=500)
    state: Optional[str] = Field(default=None, max_length=100)
    epic: Optional[str] = Field(default=None, max_length=50)

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("A party name is required.")

        return value


__all__ = [
    "ECourtsCaseResponse",
    "ECourtsEvidenceResponse",
    "ECourtsSearchRequest",
    "ECourtsSearchResponse",
    "ECourtsStatusResponse",
    "ECourtsCauseListBatchRequest",
    "ECourtsBulkRefreshRequest",
    "ECourtsLegalCheckRequest",
]