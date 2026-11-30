"""Pydantic schemas for document intelligence.

The extraction result describes what was read from a document. It never
describes what the document means. Reading the document and judging it
are separate jobs, and the second one belongs to the entity and the
classification agent.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DocumentType(str, Enum):
    PETITION = "petition"
    WRIT = "writ"
    JUDGMENT = "judgment"
    ORDER = "order"
    AFFIDAVIT = "affidavit"
    CONTRACT = "contract"
    NOTICE = "notice"
    AGREEMENT = "agreement"
    LEGAL_OPINION = "legal_opinion"
    OTHER = "other"


class Language(str, Enum):
    HINDI = "hi"
    ENGLISH = "en"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class ProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    # Some pages were read and some were not, or a page was read and
    # held no text. The document was read, but not all of it.
    PARTIAL = "partial"
    # Everything was read, but what was read is not good enough to be
    # trusted without a human looking at it.
    LOW_QUALITY = "low_quality"
    FAILED = "failed"


class PageQuality(str, Enum):
    """How good the text of one page is."""

    GOOD = "good"
    LOW = "low"
    EMPTY = "empty"
    FAILED = "failed"


class DocumentMetadata(BaseModel):
    filename: str
    content_type: str | None = None
    file_size: int | None = None
    page_count: int | None = None


class Entity(BaseModel):
    text: str
    label: str
    start: int | None = None
    end: int | None = None
    confidence: float | None = None


class Provision(BaseModel):
    model_config = ConfigDict(extra="allow")

    provision_type: str
    text: str
    citation: str | None = None
    relevance_score: float | None = None
    act: str | None = None
    section: str | None = None
    statute_era: str | None = None
    is_historical: bool = False
    is_current: bool = False
    current_equivalent: str | None = None
    historical_equivalent: str | None = None
    offense_or_subject: str | None = None
    key_ingredients: list[str] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)
    confidence: float | None = None
    char_start: int | None = None
    char_end: int | None = None
    evidence_snippet: str | None = None
    is_authoritative_valid: bool = True
    validation_source: str | None = None
    validation_notes: str | None = None


class PageExtraction(BaseModel):
    """One page of a document and the text that was read from it.

    ``text`` is the normalized text of the page, which is what the
    downstream natural language processing works on. ``source_text``
    is the text as it was found in the file, before normalization.

    The two are not interchangeable. Normalization rewrites line
    endings, composes Unicode, and collapses whitespace, so a
    character offset in one is not the same offset in the other. The
    page number is what ties the two together, and it is exact.
    """

    page_number: int
    text: str
    char_count: int
    is_ocr: bool = False
    source_text: str = ""
    # How this page was read: "native", "ocr", or "failed".
    extraction_method: str = "native"
    ocr_confidence: float | None = None
    word_count: int = 0
    quality_status: PageQuality = PageQuality.GOOD
    language: Language = Language.UNKNOWN
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class DocExtractionRequest(BaseModel):
    """A validated request to read one document.

    The request names a document that the caller has already checked is
    inside the authorized scope. The path is a reference to a stored
    file, not the document itself.
    """

    model_config = ConfigDict(extra="forbid")

    document_id: str
    storage_path: str
    filename: str
    mime_type: str | None = None
    file_size: int | None = None
    language_preference: str | None = None
    ocr_dpi: int = 200
    max_pages: int | None = None

    @field_validator("document_id", "storage_path", "filename")
    @classmethod
    def validate_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A value must not be empty.")
        return value

    @field_validator("ocr_dpi")
    @classmethod
    def validate_dpi(cls, value: int) -> int:
        if not 100 <= value <= 300:
            raise ValueError("ocr_dpi must be between 100 and 300")
        return value

    @field_validator("max_pages")
    @classmethod
    def validate_max_pages(cls, value: int | None) -> int | None:
        if value is None:
            return None
        if value < 1:
            raise ValueError("max_pages must be a positive number")
        return value


class DocExtractionResult(BaseModel):
    """What was read from one document.

    ``text`` is the normalized text of the whole document and
    ``raw_text`` is the text as it was found in the file. Nothing was
    translated, rewritten, or left out of either one, except the pages
    that were skipped, which are reported through ``truncated``.

    Normalization composes Unicode and collapses whitespace. It does
    not preserve character offsets, so an offset into ``text`` cannot
    be used against ``raw_text``. The page number is what ties the two
    together, and it is exact.
    """

    document_id: str
    status: ProcessingStatus = ProcessingStatus.COMPLETED
    language: Language = Language.UNKNOWN
    extraction_method: str = "native"
    text: str = ""
    normalized_text: str = ""
    raw_text: str = ""
    pages: list[PageExtraction] = Field(default_factory=list)
    page_count: int | None = None
    total_pages: int | None = None
    ocr_confidence: float | None = None
    ocr_word_count: int = 0
    needs_review: bool = False
    quality_status: str = "unknown"
    quality_metrics: dict[str, Any] = Field(default_factory=dict)
    quality_issues: list[str] = Field(default_factory=list)
    truncated: bool = False
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] | None = None
    processing_time_ms: int = 0
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class DocumentHandoff(BaseModel):
    """What the entity and the classification agent returned.

    A field is filled only when the agent that owns it answered. An
    agent that is unavailable is reported as a warning, never as an
    empty answer that reads like a finding.
    """

    document_id: str
    document_type: DocumentType | None = None
    document_label: str | None = None
    classification_confidence: float | None = None
    classification_model_version: str | None = None
    classification_needs_review: bool = False
    entities: list[Entity] = Field(default_factory=list)
    entity_model_version: str | None = None
    warnings: list[str] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)


class DocumentReference(BaseModel):
    """A reference to a document that is already stored.

    The reference names the stored file. It does not carry the content
    of the document, so a reference can be passed around without moving
    the document itself.
    """

    model_config = ConfigDict(extra="forbid")

    document_id: str
    storage_path: str
    filename: str
    mime_type: str | None = None
    file_size: int | None = None
__all__ = [
    "DocExtractionRequest",
    "DocExtractionResult",
    "DocumentReference",
    "DocumentHandoff",
    "DocumentMetadata",
    "DocumentType",
    "Entity",
    "Language",
    "PageExtraction",
    "PageQuality",
    "ProcessingStatus",
    "Provision",
]
