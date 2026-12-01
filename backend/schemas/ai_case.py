
from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class AICaseDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source_text: str = Field(min_length=20, max_length=20000)
    language: str = Field(default="auto", max_length=20)


class AICaseDraftResponse(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    case_type: str | None = Field(default=None, max_length=50)
    court_name: str | None = Field(default=None, max_length=255)
    case_number: str | None = Field(default=None, max_length=100)
    parties: str | None = Field(default=None, max_length=10000)
    facts: str | None = Field(default=None, max_length=20000)
    legal_issues: str | None = Field(default=None, max_length=10000)
    filing_date: date | None = None
    incident_date: date | None = None
    missing_fields: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
