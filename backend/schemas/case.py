from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CaseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)

    case_type: str | None = Field(default=None, max_length=50)
    court_name: str | None = Field(default=None, max_length=255)
    case_number: str | None = Field(default=None, max_length=100)
    parties: str | None = Field(default=None, max_length=10000)
    facts: str | None = Field(default=None, max_length=20000)
    legal_issues: str | None = Field(default=None, max_length=10000)
    filing_date: date | None = None
    incident_date: date | None = None


class CaseUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=10000)

    case_type: str | None = Field(default=None, max_length=50)
    court_name: str | None = Field(default=None, max_length=255)
    case_number: str | None = Field(default=None, max_length=100)
    parties: str | None = Field(default=None, max_length=10000)
    facts: str | None = Field(default=None, max_length=20000)
    legal_issues: str | None = Field(default=None, max_length=10000)
    filing_date: date | None = None
    incident_date: date | None = None


class CaseResponse(BaseModel):
    id: UUID
    owner_id: UUID
    title: str
    description: str | None
    status: str

    case_type: str | None
    court_name: str | None
    case_number: str | None
    parties: str | None
    facts: str | None
    legal_issues: str | None
    filing_date: date | None
    incident_date: date | None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)