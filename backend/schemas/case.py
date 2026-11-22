from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CaseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    language: str | None = Field(default=None, pattern="^(en|hi|mixed)$")
    intake_request_id: UUID | None = None

    case_type: str | None = Field(default=None, max_length=50)
    court_name: str | None = Field(default=None, max_length=255)
    case_number: str | None = Field(default=None, max_length=100)
    parties: str | None = Field(default=None, max_length=10000)
    facts: str | None = Field(default=None, max_length=20000)
    legal_issues: str | None = Field(default=None, max_length=10000)
    filing_date: date | None = None
    incident_date: date | None = None
    security_level: str | None = Field(default="PRIVATE", pattern="^(PRIVATE|RESTRICTED|PUBLIC)$")


class CaseUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    language: str | None = Field(default=None, pattern="^(en|hi|mixed)$")

    case_type: str | None = Field(default=None, max_length=50)
    court_name: str | None = Field(default=None, max_length=255)
    case_number: str | None = Field(default=None, max_length=100)
    parties: str | None = Field(default=None, max_length=10000)
    facts: str | None = Field(default=None, max_length=20000)
    legal_issues: str | None = Field(default=None, max_length=10000)
    filing_date: date | None = None
    incident_date: date | None = None
    security_level: str | None = Field(default=None, pattern="^(PRIVATE|RESTRICTED|PUBLIC)$")


class CaseResponse(BaseModel):
    id: UUID
    owner_id: UUID
    title: str
    description: str | None
    language: str | None = None
    status: str
    security_level: str = "PRIVATE"

    case_type: str | None
    court_name: str | None
    case_number: str | None
    parties: str | None
    facts: str | None
    legal_issues: str | None
    filing_date: date | None
    incident_date: date | None

    citation: str | None = None
    bench: str | None = None
    judges: str | None = None
    judgment_date: date | None = None
    legal_provisions: list[str] = Field(default_factory=list)
    procedural_history: str | None = None
    outcome: str | None = None
    has_judgment_document: bool = False
    document_count: int = 0

    @field_validator("legal_provisions", mode="before")
    @classmethod
    def _coerce_legal_provisions(cls, v: object) -> list[str]:
        if not v:
            return []
        if isinstance(v, list):
            return [str(x) for x in v]
        return []

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CaseListResponse(BaseModel):
    """Paginated list of cases."""

    model_config = ConfigDict(from_attributes=True)

    items: list[CaseResponse]
    total: int
    page: int
    page_size: int

