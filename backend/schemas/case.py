from datetime import date, datetime
from typing import Literal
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
    status: str | None = Field(default=None, pattern="^(ACTIVE|ARCHIVED|CLOSED)$")

    case_type: str | None = Field(default=None, max_length=50)
    court_name: str | None = Field(default=None, max_length=255)
    case_number: str | None = Field(default=None, max_length=100)
    parties: str | None = Field(default=None, max_length=10000)
    facts: str | None = Field(default=None, max_length=20000)
    legal_issues: str | None = Field(default=None, max_length=10000)
    filing_date: date | None = None
    incident_date: date | None = None
    security_level: str | None = Field(default=None, pattern="^(PRIVATE|RESTRICTED|PUBLIC)$")

    citation: str | None = Field(default=None, max_length=500)
    bench: str | None = Field(default=None, max_length=255)
    judges: str | None = Field(default=None, max_length=500)
    procedural_history: str | None = Field(default=None, max_length=20000)
    outcome: str | None = Field(default=None, max_length=10000)
    judgment_date: date | None = None
    legal_provisions: list[str] | None = None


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


class CaseCollaboratorInvite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: UUID
    access_role: str = Field(default="VIEWER", pattern="^(VIEWER|EDITOR)$")
    expires_at: datetime | None = None


class CaseCollaboratorResponse(BaseModel):
    user_id: UUID
    email: str
    full_name: str
    access_role: str
    granted_at: datetime
    revoked_at: datetime | None = None
    expires_at: datetime | None = None
    granted_by: UUID | None = None

    model_config = ConfigDict(from_attributes=True)


class CaseWorkspaceSummary(BaseModel):
    case: CaseResponse
    role: str
    document_count: int
    verified_document_count: int
    analysis_count: int
    collaborator_count: int


class CaseAccessMember(BaseModel):
    user_id: UUID
    case_id: UUID
    access_role: str
    email: str
    full_name: str | None = None
    granted_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GrantAccessRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    user_email_or_id: str = Field(min_length=1, max_length=255)
    access_role: Literal["VIEWER", "EDITOR"] = "VIEWER"
