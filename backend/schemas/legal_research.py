"""API schemas for legal research.

The response reports what the research found. It separates the source
material from the generated answer, and it reports the sources as
unverified: the research agent does not check a passage against the
document it came from.
"""

import re
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _check_http_url(url: Optional[str]) -> Optional[str]:
    if url is None:
        return None
    cleaned = url.strip()
    if not cleaned:
        return None
    if not re.match(r"^https?://[^\s/$.?#].[^\s]*$", cleaned, re.IGNORECASE):
        raise ValueError("URL must start with http:// or https:// and be a valid web address.")
    return cleaned


class LegalResearchRequest(BaseModel):
    """Validated HTTP request for a legal research question."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(
        min_length=1,
        max_length=4_000,
        description="The legal question to research.",
    )

    document_ids: List[UUID | str] = Field(
        default_factory=list,
        max_length=50,
        description=(
            "Authorized documents of the case to research within. When "
            "empty, every processed document of the case is searched."
        ),
    )

    courtroom_session_id: Optional[UUID] = Field(
        default=None,
        description="Associate this request with an owned courtroom session in the same case.",
    )

    language: str = Field(
        default="en",
        max_length=10,
        pattern=r"^(en|hi|mixed|hinglish)$",
        description="Language of the answer: en, hi, mixed or hinglish.",
    )

    top_k: int = Field(
        default=8,
        ge=1,
        le=20,
        description="Maximum number of passages to retrieve.",
    )

    filters: Dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Corpus filters. Only the filters the corpus actually carries "
            "are applied; the rest are reported as unsupported."
        ),
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("The research question must not be empty.")
        return value

    @field_validator("document_ids")
    @classmethod
    def validate_document_ids(cls, value: List[str]) -> List[str]:
        cleaned = [item.strip() for item in value if item.strip()]

        if len(cleaned) != len(value):
            raise ValueError("A document identifier must not be empty.")

        return cleaned


class ResearchSourceResponse(BaseModel):
    """One source the research answer rests on."""

    model_config = ConfigDict(extra="forbid")

    id: str
    label: str = ""
    kind: str = "case_document"

    document_id: Optional[str] = None
    chunk_id: Optional[str] = None
    page: Optional[int] = None
    filename: Optional[str] = None

    title: Optional[str] = None
    court: Optional[str] = None
    citation: Optional[str] = None
    judgment_date: Optional[str] = None
    url: Optional[str] = None
    retrieval_method: Optional[str] = None
    linked_entities: List[str] = Field(default_factory=list)

    excerpt: str = ""
    score: Optional[float] = None

    status: str = "unverified"
    support_status: str = "not_evaluated"
    reason: Optional[str] = None

    @field_validator("url")
    @classmethod
    def _validate_url(cls, v: Optional[str]) -> Optional[str]:
        return _check_http_url(v)


class LegalResearchResponse(BaseModel):
    """The result of a legal research request."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    courtroom_session_id: Optional[str] = None
    request_id: Optional[str] = None
    query: str
    language: str = "en"

    status: str = "success"
    outcome: str = "answered"
    user_message: Optional[str] = None

    answer: Optional[str] = None
    short_answer: Optional[str] = None
    legal_principles: Optional[str] = None
    supporting_sources: Optional[str] = None
    conflicts_and_gaps: Optional[str] = None
    limitations: Optional[str] = None

    sources: List[ResearchSourceResponse] = Field(default_factory=list)
    verified_citations: List[Dict[str, Any]] = Field(default_factory=list)
    statutory_crosswalk: List[Dict[str, Any]] = Field(default_factory=list)
    evidence_count: int = 0

    retrieval: Dict[str, Any] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)


__all__ = [
    "LegalResearchRequest",
    "LegalResearchResponse",
    "ResearchSourceResponse",
]
