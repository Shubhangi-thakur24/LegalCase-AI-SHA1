from __future__ import annotations

from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DraftStreamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    user_query: str = Field(min_length=1, max_length=4000)
    draft_type: str = Field(default="bail", pattern=r"^(bail|anticipatory_bail|quashing|appeal|writ|civil_suit|legal_notice|affidavit)$")
    language: str = Field(default="en", pattern=r"^(en|hi|bilingual)$")
    existing_draft: Optional[str] = Field(default=None, max_length=50000)
    current_section: Optional[str] = Field(default=None, max_length=50)


class DraftSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    draft_text: str = Field(max_length=50000)
    draft_html: Optional[str] = Field(default=None, max_length=100000)
    draft_type: str = Field(default="bail", pattern=r"^(bail|anticipatory_bail|quashing|appeal|writ|civil_suit|legal_notice|affidavit)$")
    language: str = Field(default="en", pattern=r"^(en|hi|bilingual)$")


class DraftTransformRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    selected_text: str = Field(min_length=1, max_length=5000)
    transform_type: str = Field(pattern=r"^(strengthen_with_precedent|translate_bilingual|convert_to_grounds|audit_factual_consistency)$")
    language: str = Field(default="en", pattern=r"^(en|hi)$")
    draft_type: str = Field(default="bail", pattern=r"^(bail|anticipatory_bail|quashing|appeal|writ|civil_suit|legal_notice|affidavit)$")


class CitationVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    draft_text: str = Field(min_length=1, max_length=50000)
    language: str = Field(default="en", pattern=r"^(en|hi)$")


class DraftExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    draft_text: str = Field(min_length=1, max_length=50000)
    format: str = Field(default="docx", pattern=r"^(docx|pdf|txt)$")
    language: str = Field(default="en", pattern=r"^(en|hi)$")
    include_authorities_index: bool = Field(default=True)


class DraftStreamResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_step: Optional[dict[str, Any]] = None
    citations: Optional[list[Any]] = None
    token: Optional[str] = None
    done: Optional[dict[str, Any]] = None


class TransformResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transformed_text: str
    transform_type: str
    language: str


class CitationAuditReportResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_citations: int = 0
    verified_with_order: int = 0
    docket_status_only: int = 0
    unverified: int = 0
    regime_mismatch: int = 0
    fact_missing: int = 0
    citations: list[dict[str, Any]] = Field(default_factory=list)


class ExportResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str
    format: str
    filename: str
    language: str
