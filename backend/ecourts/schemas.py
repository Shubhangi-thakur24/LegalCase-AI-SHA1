"""Pydantic schemas for normalized eCourtsIndia Partner API responses."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DateRangeValidation(BaseModel):
    """Validation outcome for date fields in a case record."""

    filing_date_valid: bool = True
    decision_date_valid: bool = True
    next_hearing_date_valid: bool = True
    date_ordering_valid: bool = True
    warnings: list[str] = Field(default_factory=list)


class CaseRecord(BaseModel):
    """Normalized court case record from the eCourtsIndia Partner API."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    id: str | None = None
    cnr: str | None = None
    case_type: str | None = None
    case_status: str | None = None
    filing_number: str | None = None
    filing_date: str | None = None
    registration_number: str | None = None
    registration_date: str | None = None
    next_hearing_date: str | None = None
    decision_date: str | None = None
    judges: list[str] = Field(default_factory=list)
    petitioners: list[str] = Field(default_factory=list)
    petitioner_advocates: list[str] = Field(default_factory=list)
    respondents: list[str] = Field(default_factory=list)
    respondent_advocates: list[str] = Field(default_factory=list)
    acts_and_sections: list[str] = Field(default_factory=list)
    court_code: str | None = None
    court_name: str | None = None
    judicial_section: str | None = None
    case_category: str | None = None
    bench_type: str | None = None
    ai_keywords: list[str] = Field(default_factory=list)
    first_hearing_date: str | None = None
    last_hearing_date: str | None = None
    state_code: str | None = None
    district_code: str | None = None
    has_orders: bool = False
    has_judgments: bool = False
    order_count: int = 0
    interim_order_count: int = 0
    judgment_count: int = 0
    hearing_count: int = 0
    filing_year: int | None = None
    decision_year: int | None = None

    # Provenance and validation fields
    source_provider: str = "ecourtsindia"
    source_response_id: str | None = None
    retrieval_timestamp: datetime | None = None
    search_query: str | None = None
    search_page_size: int | None = None
    search_page_number: int | None = None
    validation_warnings: list[str] = Field(default_factory=list)
    raw_source: dict[str, Any] | None = None

    @field_validator("judges", "petitioners", "petitioner_advocates",
                     "respondents", "respondent_advocates", "acts_and_sections",
                     "ai_keywords", "validation_warnings", mode="before")
    @classmethod
    def _coerce_list(cls, value: Any) -> list[Any]:
        if value is None:
            return []
        if isinstance(value, list):
            return value
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            return [stripped]
        return [value]

    @field_validator("district_code", mode="before")
    @classmethod
    def _coerce_district_code(cls, value: Any) -> Any:
        """Accept the district code in the form the provider sends it.

        The provider returns the district code as a number in one
        response and as a string in another, so the field is coerced
        rather than left to fail validation.
        """

        if value is None or isinstance(value, str):
            return value

        if isinstance(value, bool):
            return None

        if isinstance(value, int):
            return str(value)

        if isinstance(value, float):
            return str(int(value))

        return None

    @field_validator("has_orders", "has_judgments", mode="before")
    @classmethod
    def _coerce_bool(cls, value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if value is None:
            return False
        if isinstance(value, str):
            return value.strip().lower() in {"true", "1", "yes"}
        if isinstance(value, (int, float)):
            return bool(value)
        return False

    @field_validator("order_count", "interim_order_count", "judgment_count",
                     "hearing_count", "filing_year", "decision_year", mode="before")
    @classmethod
    def _coerce_int(cls, value: Any) -> int | None:
        if value is None:
            return None
        if isinstance(value, bool):
            return 0 if not value else 1
        if isinstance(value, int):
            return value
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return None
            try:
                return int(stripped)
            except ValueError:
                return None
        if isinstance(value, (int, float)):
            try:
                return int(value)
            except (TypeError, ValueError):
                return None
        return None

    @property
    def case_identifier(self) -> str:
        """Return the most reliable case identifier available."""
        return self.cnr or self.id or self.filing_number or self.registration_number or ""

    @property
    def has_metadata_only(self) -> bool:
        """True when no judgment or order text is confirmed available."""
        return not self.has_judgments and not self.has_orders

    def add_warning(self, warning: str) -> None:
        if warning not in self.validation_warnings:
            self.validation_warnings.append(warning)


class CaseSearchResponse(BaseModel):
    """Response envelope for case search requests."""

    model_config = ConfigDict(populate_by_name=True)

    query: str
    page_size: int
    page_number: int
    total_results: int | None = None
    total_pages: int | None = None
    has_more: bool = False
    cases: list[CaseRecord] = Field(default_factory=list)
    provider: str = "ecourtsindia"
    retrieval_timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    request_id: str | None = None
    raw_response: dict[str, Any] | None = None
    warnings: list[str] = Field(default_factory=list)
    failed: bool = False
    error: str | None = None


class CapabilitiesResponse(BaseModel):
    """Response from the provider capabilities endpoint."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    provider: str = "ecourtsindia"
    retrieval_timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    raw_response: dict[str, Any] | None = None
    endpoints: list[str] = Field(default_factory=list)
    supported_search_types: list[str] = Field(default_factory=list)
    supported_court_codes: list[str] = Field(default_factory=list)
    rate_limits: dict[str, Any] = Field(default_factory=dict)
    document_availability: dict[str, Any] = Field(default_factory=dict)
