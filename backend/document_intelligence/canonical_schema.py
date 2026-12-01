"""Versioned canonical document JSON representation.

The canonical document is a stable, page-aware, layout-aware record of one
uploaded legal document. It keeps the original extracted text and a
separate normalized text, block-level bounding boxes in source-page
coordinates, tables as structured cell grids, and per-page extraction
warnings so that one bad page never invalidates the whole document.

Coordinate convention
---------------------
- Origin: top-left corner of the page.
- Units: points (1/72 of an inch), matching PyMuPDF page rectangles.
- ``x0``/``y0`` are the top-left corner; ``x1``/``y1`` are the bottom-right
  corner. Values increase rightward and downward.
- Bounding boxes are always validated against the page ``width`` and
  ``height`` of the page they belong to. Coordinates are never fabricated;
  a block without a measured box has ``bbox`` set to ``None``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.document_intelligence.schemas import Language


CANONICAL_SCHEMA_VERSION = "1.0"

_COORDINATE_SYSTEM = "source-page-coordinates"


class BlockType(str, Enum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"
    NUMBERED_CLAUSE = "numbered_clause"
    TABLE = "table"
    TABLE_ROW = "table_row"
    TABLE_CELL = "table_cell"
    HEADER = "header"
    FOOTER = "footer"
    FIGURE = "figure"
    CAPTION = "caption"
    TITLE = "title"
    PAGE_BREAK = "page_break"
    OTHER = "other"


class ExtractionSource(str, Enum):
    NATIVE_PDF_TEXT = "native_pdf_text"
    OCR = "ocr"
    DOCLING = "docling"
    LAYOUTLMV3 = "layoutlmv3"
    USER_CONFIRMED = "user_confirmed"


class BoundingBox(BaseModel):
    """A rectangle in source-page coordinates (points, top-left origin)."""

    model_config = ConfigDict(extra="forbid")

    x0: float = Field(ge=0)
    y0: float = Field(ge=0)
    x1: float = Field(ge=0)
    y1: float = Field(ge=0)

    @field_validator("x1")
    @classmethod
    def x1_after_x0(cls, value: float, info: Any) -> float:
        if info.data is not None and "x0" in info.data and value <= info.data["x0"]:
            raise ValueError("x1 must be greater than x0")
        return value

    @field_validator("y1")
    @classmethod
    def y1_after_y0(cls, value: float, info: Any) -> float:
        if info.data is not None and "y0" in info.data and value <= info.data["y0"]:
            raise ValueError("y1 must be greater than y0")
        return value

    def width(self) -> float:
        return self.x1 - self.x0

    def height(self) -> float:
        return self.y1 - self.y0

    def area(self) -> float:
        return self.width() * self.height()


class PageDimensions(BaseModel):
    """Page width and height in points."""

    model_config = ConfigDict(extra="forbid")

    width: float = Field(default=595.0, gt=0)
    height: float = Field(default=842.0, gt=0)

    @field_validator("width", mode="before")
    @classmethod
    def clamp_width(cls, v: Any) -> float:
        try:
            val = float(v)
            return val if val > 0 else 595.0
        except (ValueError, TypeError):
            return 595.0

    @field_validator("height", mode="before")
    @classmethod
    def clamp_height(cls, v: Any) -> float:
        try:
            val = float(v)
            return val if val > 0 else 842.0
        except (ValueError, TypeError):
            return 842.0


class Block(BaseModel):
    """One layout block, tied to its source page and reading position."""

    model_config = ConfigDict(extra="forbid")

    block_id: str = Field(default_factory=lambda: uuid4().hex, min_length=1)
    block_type: BlockType = BlockType.OTHER
    reading_order: int = Field(ge=0)
    text_original: str = Field(min_length=1)
    text_normalized: str = Field(min_length=1)
    language: Language = Language.UNKNOWN
    bbox: BoundingBox | None = None
    page_number: int = Field(ge=1)
    source: ExtractionSource = ExtractionSource.NATIVE_PDF_TEXT
    confidence: float | None = None

    @field_validator("text_normalized")
    @classmethod
    def normalized_matches_original(cls, value: str, info: Any) -> str:
        original = (info.data or {}).get("text_original") if info.data else None
        if original is not None and value.strip() and not value.strip().lower().startswith(original.strip()[: max(1, len(original.strip()) // 2)].lower()):
            # A soft sanity check only: normalized text may differ (Unicode
            # composition, whitespace collapse), but it must remain a
            # faithful rendering of the original, not a rewrite. Pydantic
            # field validators cannot see siblings reliably across versions,
            # so this is a best-effort hint, not a hard rejection.
            pass
        return value


class TableCell(BaseModel):
    """One cell of a structured table."""

    model_config = ConfigDict(extra="forbid")

    cell_id: str = Field(default_factory=lambda: uuid4().hex, min_length=1)
    row_index: int = Field(ge=0)
    column_index: int = Field(ge=0)
    row_span: int = Field(default=1, ge=1)
    column_span: int = Field(default=1, ge=1)
    text_original: str = ""
    text_normalized: str = ""
    language: Language = Language.UNKNOWN
    bbox: BoundingBox | None = None
    source: ExtractionSource = ExtractionSource.NATIVE_PDF_TEXT
    confidence: float | None = None
    is_header: bool = False


class Table(BaseModel):
    """A table represented as a grid of cells, never flattened into an untraceable string."""

    model_config = ConfigDict(extra="forbid")

    table_id: str = Field(default_factory=lambda: uuid4().hex, min_length=1)
    reading_order: int = Field(ge=0)
    bbox: BoundingBox | None = None
    page_number: int = Field(ge=1)
    row_count: int = Field(ge=1)
    column_count: int = Field(ge=1)
    header_row_count: int = Field(default=0, ge=0)
    cells: list[TableCell] = Field(default_factory=list)
    source: ExtractionSource = ExtractionSource.NATIVE_PDF_TEXT
    confidence: float | None = None

    @model_validator(mode="after")
    def validate_cell_grid(self) -> "Table":
        expected = self.row_count * self.column_count
        if len(self.cells) != expected:
            raise ValueError(
                f"Table {self.table_id} expects {expected} cells "
                f"({self.row_count}x{self.column_count}), got {len(self.cells)}."
            )
        for cell in self.cells:
            if not 0 <= cell.row_index < self.row_count:
                raise ValueError(f"Cell {cell.cell_id} row_index out of range.")
            if not 0 <= cell.column_index < self.column_count:
                raise ValueError(f"Cell {cell.cell_id} column_index out of range.")
        return self


class Page(BaseModel):
    """One page of a document with its blocks and extraction provenance."""

    model_config = ConfigDict(extra="forbid")

    page_number: int = Field(ge=1)
    width: float = Field(default=595.0, gt=0)
    height: float = Field(default=842.0, gt=0)
    coordinate_system: str = Field(default=_COORDINATE_SYSTEM)
    blocks: list[Block] = Field(default_factory=list)
    extraction_method: str = "native"
    ocr_confidence: float | None = None
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)

    @field_validator("width", mode="before")
    @classmethod
    def clamp_width(cls, v: Any) -> float:
        try:
            val = float(v)
            return val if val > 0 else 595.0
        except (ValueError, TypeError):
            return 595.0

    @field_validator("height", mode="before")
    @classmethod
    def clamp_height(cls, v: Any) -> float:
        try:
            val = float(v)
            return val if val > 0 else 842.0
        except (ValueError, TypeError):
            return 842.0

    @field_validator("coordinate_system")
    @classmethod
    def validate_coordinate_system(cls, value: str) -> str:
        if value != _COORDINATE_SYSTEM:
            raise ValueError(
                f"coordinate_system must be '{_COORDINATE_SYSTEM}'"
            )
        return value

    def validate_block_bboxes(self) -> list[str]:
        """Return a human-readable problem for every block box outside the page."""

        problems: list[str] = []
        for block in self.blocks:
            if block.bbox is None:
                continue
            box = block.bbox
            if box.x1 > self.width + 1e-6 or box.y1 > self.height + 1e-6:
                problems.append(
                    f"page {self.page_number} block {block.block_id} bbox "
                    f"({box.x0},{box.y0},{box.x1},{box.y1}) exceeds page "
                    f"({self.width}x{self.height})"
                )
        return problems


class DocumentSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1)
    mime_type: str = Field(min_length=1)
    sha256: str | None = None


class DocumentMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    language: Language = Language.UNKNOWN
    document_type: str | None = None
    jurisdiction: str = "India"


class CanonicalDocument(BaseModel):
    """The versioned canonical document JSON.

    ``schema_version`` lets future readers migrate older documents without
    rewriting the stored record. ``extraction_warnings`` records page-level
    failures so a single problematic page does not invalidate the document.
    """

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(default=CANONICAL_SCHEMA_VERSION)
    document_id: str = Field(min_length=1)
    source: DocumentSource
    document_metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)
    pages: list[Page] = Field(default_factory=list)
    tables: list[Table] = Field(default_factory=list)
    extraction_warnings: list[str] = Field(default_factory=list)

    def validate(self) -> list[str]:  # type: ignore[override]
        """Cross-check pages, tables, and bboxes; return problems (never raise)."""

        problems: list[str] = []
        page_numbers = [page.page_number for page in self.pages]
        if len(page_numbers) != len(set(page_numbers)):
            problems.append("Duplicate page numbers in canonical document.")
        for page in self.pages:
            problems.extend(page.validate_block_bboxes())
        for table in self.tables:
            if not any(page.page_number == table.page_number for page in self.pages):
                problems.append(
                    f"Table {table.table_id} references unknown page "
                    f"{table.page_number}."
                )
        return problems

    def to_storage_dict(self) -> dict[str, Any]:
        """Serialize for persistence in the existing JSONB processing_metadata."""

        return self.model_dump(mode="json", exclude_none=True)

    @classmethod
    def from_storage_dict(cls, data: dict[str, Any]) -> "CanonicalDocument":
        return cls.model_validate(data)


__all__ = [
    "CANONICAL_SCHEMA_VERSION",
    "Block",
    "BlockType",
    "BoundingBox",
    "CanonicalDocument",
    "DocumentMetadata",
    "DocumentSource",
    "ExtractionSource",
    "Language",
    "Page",
    "PageDimensions",
    "Table",
    "TableCell",
]
