from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional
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


# ---------------------------------------------------------------------------
# Document-centric Legal Editor Workspace schemas
# ---------------------------------------------------------------------------


class MarginsSchema(BaseModel):
    model_config = ConfigDict(extra="ignore")

    top: float = Field(default=25.4, ge=5, le=80)
    bottom: float = Field(default=25.4, ge=5, le=80)
    left: float = Field(default=25.4, ge=5, le=80)
    right: float = Field(default=25.4, ge=5, le=80)


class PageBorderSchema(BaseModel):
    model_config = ConfigDict(extra="ignore")

    enabled: bool = False
    color: str = Field(default="#cbd5e1", max_length=32)
    widthPx: float = Field(default=1, ge=0.5, le=8)
    style: Literal["solid", "double", "dashed"] = "solid"


class PageSettingsSchema(BaseModel):
    model_config = ConfigDict(extra="ignore")

    size: Literal["A4", "Letter", "Legal", "Custom"] = "A4"
    widthMm: float = Field(default=210, ge=80, le=600)
    heightMm: float = Field(default=297, ge=80, le=800)
    orientation: Literal["portrait", "landscape"] = "portrait"
    marginPreset: Literal["normal", "narrow", "moderate", "wide", "court_filing", "custom"] = "normal"
    marginsMm: MarginsSchema = Field(default_factory=MarginsSchema)
    background: str = Field(default="#ffffff", max_length=32)
    border: PageBorderSchema = Field(default_factory=PageBorderSchema)
    pageGapPx: int = Field(default=28, ge=8, le=80)


class HeaderConfigSchema(BaseModel):
    model_config = ConfigDict(extra="ignore")

    enabled: bool = False
    contentHtml: str = Field(default="", max_length=20000)
    align: Literal["left", "center", "right"] = "center"
    logoDataUrl: Optional[str] = Field(default=None, max_length=2_500_000)
    documentTitleText: str = Field(default="", max_length=255)
    courtOrOrgName: str = Field(default="", max_length=255)
    differentFirstPage: bool = False
    differentOddEven: bool = False
    firstPageHtml: str = Field(default="", max_length=20000)
    evenPageHtml: str = Field(default="", max_length=20000)
    heightPx: int = Field(default=48, ge=24, le=180)


class FooterConfigSchema(BaseModel):
    model_config = ConfigDict(extra="ignore")

    enabled: bool = True
    contentHtml: str = Field(default="", max_length=20000)
    align: Literal["left", "center", "right"] = "right"
    documentReference: str = Field(default="", max_length=255)
    dateText: str = Field(default="", max_length=120)
    showPageNumber: bool = True
    pageNumberPosition: Literal["top", "bottom"] = "bottom"
    pageNumberAlign: Literal["left", "center", "right"] = "right"
    pageNumberFormat: Literal["decimal", "roman_lower", "roman_upper"] = "decimal"
    startNumber: int = Field(default=1, ge=1, le=9999)
    hideFirstPageNumber: bool = False
    differentFirstPage: bool = False
    differentOddEven: bool = False
    firstPageHtml: str = Field(default="", max_length=20000)
    evenPageHtml: str = Field(default="", max_length=20000)
    heightPx: int = Field(default=44, ge=24, le=180)


class LegalDocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(default="Untitled Document", min_length=1, max_length=255)
    document_type: str = Field(default="blank", min_length=1, max_length=64)
    language: str = Field(default="en", pattern=r"^(en|hi|bilingual)$")
    case_id: Optional[UUID] = None
    content: str = Field(default="", max_length=500000)
    content_html: Optional[str] = Field(default=None, max_length=2_000_000)
    editor_json: Optional[dict[str, Any]] = None
    page_settings: Optional[PageSettingsSchema] = None
    header_config: Optional[HeaderConfigSchema] = None
    footer_config: Optional[FooterConfigSchema] = None
    autosave_enabled: bool = True


class LegalDocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    document_type: Optional[str] = Field(default=None, min_length=1, max_length=64)
    language: Optional[str] = Field(default=None, pattern=r"^(en|hi|bilingual)$")
    case_id: Optional[UUID] = None
    clear_case: bool = False
    page_settings: Optional[PageSettingsSchema] = None
    header_config: Optional[HeaderConfigSchema] = None
    footer_config: Optional[FooterConfigSchema] = None
    autosave_enabled: Optional[bool] = None
    expected_version: Optional[int] = Field(default=None, ge=1)


class LegalDocumentSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    document_type: Optional[str] = Field(default=None, min_length=1, max_length=64)
    language: Optional[str] = Field(default=None, pattern=r"^(en|hi|bilingual)$")
    content: str = Field(default="", max_length=500000)
    content_html: Optional[str] = Field(default=None, max_length=4_000_000)
    editor_json: Optional[dict[str, Any]] = None
    page_settings: Optional[PageSettingsSchema] = None
    header_config: Optional[HeaderConfigSchema] = None
    footer_config: Optional[FooterConfigSchema] = None
    page_count: int = Field(default=1, ge=1, le=2000)
    autosave_enabled: Optional[bool] = None
    expected_version: Optional[int] = Field(default=None, ge=1)
    force_overwrite: bool = False


class LegalDocumentDuplicateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: Optional[str] = Field(default=None, min_length=1, max_length=255)


class LegalDocumentExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format: Literal["docx", "pdf", "html", "txt"] = "docx"
    include_authorities_index: bool = False


class LegalDocumentShareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: str = Field(min_length=3, max_length=255)
    role: Literal["VIEWER", "EDITOR"] = "VIEWER"


class LegalDocumentSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    case_id: Optional[UUID] = None
    case_title: Optional[str] = None
    title: str
    document_type: str
    language: str
    preview: str
    page_count: int
    autosave_enabled: bool
    version: int
    last_saved_status: str
    access_role: str = "OWNER"
    created_at: datetime
    updated_at: datetime
    last_opened_at: Optional[datetime] = None


class LegalDocumentResponse(LegalDocumentSummaryResponse):
    content: str
    content_html: Optional[str] = None
    editor_json: Optional[dict[str, Any]] = None
    page_settings: dict[str, Any]
    header_config: dict[str, Any]
    footer_config: dict[str, Any]


class LegalDocumentListResponse(BaseModel):
    items: list[LegalDocumentSummaryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class EditorAssetUploadResponse(BaseModel):
    asset_id: str
    mime_type: str
    width: int
    height: int
    size_bytes: int
    data_url: str


class StandaloneDraftStreamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    user_query: str = Field(min_length=1, max_length=4000)
    draft_type: str = Field(default="bail", min_length=1, max_length=64)
    language: str = Field(default="en", pattern=r"^(en|hi|bilingual)$")
    existing_draft: Optional[str] = Field(default=None, max_length=100000)
    current_section: Optional[str] = Field(default=None, max_length=80)
    case_id: Optional[UUID] = None


class StandaloneTransformRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    selected_text: str = Field(min_length=1, max_length=12000)
    transform_type: Literal[
        "improve_legal_language",
        "rewrite_selection",
        "summarize_selection",
        "explain_legal_terminology",
        "draft_clauses",
        "suggest_headings",
        "check_consistency",
        "identify_missing_sections",
        "strengthen_with_precedent",
        "translate_bilingual",
        "convert_to_grounds",
        "audit_factual_consistency",
    ]
    language: str = Field(default="en", pattern=r"^(en|hi)$")
    draft_type: str = Field(default="blank", min_length=1, max_length=64)
    case_id: Optional[UUID] = None
    full_document_text: Optional[str] = Field(default=None, max_length=100000)


class StandaloneCitationVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    draft_text: str = Field(min_length=1, max_length=100000)
    language: str = Field(default="en", pattern=r"^(en|hi)$")
    case_id: Optional[UUID] = None
