"""Optional Docling-backed layout-aware document extraction.

Docling is an optional dependency. This module never imports docling at
import time and is disabled unless
``document_intelligence_docling_enabled`` is true and docling is
installed. When Docling is unavailable the extractor reports that fact
and the existing pymupdf + tesseract pipeline in
``backend.documents.processor`` remains the extraction path.

The extractor prefers native PDF text and falls back to the existing OCR
engine for pages where native text is missing or inadequate. Every block
keeps its source-page bounding box, reading order, language, and
extraction provenance, and every page records its own failures.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.core.config import get_settings
from backend.document_intelligence.canonical_schema import (
    Block,
    BlockType,
    BoundingBox,
    CanonicalDocument,
    DocumentMetadata,
    DocumentSource,
    ExtractionSource,
    Language,
    Page,
    Table,
    TableCell,
)
from backend.document_intelligence.schemas import Language as PipelineLanguage
from backend.documents.language_detector import detect_language
from backend.documents.normalizer import normalize_text
from backend.documents.ocr_engine import extract_image_object

logger = logging.getLogger(__name__)

_MIN_NATIVE_TEXT_CHARS = 10

# Map block-ish labels Docling may produce to the canonical block types.
_DOCLING_BLOCK_TYPE_BY_NAME = {
    "title": BlockType.TITLE,
    "section-header": BlockType.HEADING,
    "heading": BlockType.HEADING,
    "text": BlockType.PARAGRAPH,
    "paragraph": BlockType.PARAGRAPH,
    "list-item": BlockType.LIST_ITEM,
    "list item": BlockType.LIST_ITEM,
    "table": BlockType.TABLE,
    "table_row": BlockType.TABLE_ROW,
    "table cell": BlockType.TABLE_CELL,
    "header": BlockType.HEADER,
    "page-header": BlockType.HEADER,
    "footer": BlockType.FOOTER,
    "page-footer": BlockType.FOOTER,
    "picture": BlockType.FIGURE,
    "figure": BlockType.FIGURE,
    "caption": BlockType.CAPTION,
    "code": BlockType.OTHER,
    "formula": BlockType.OTHER,
}


@dataclass
class DoclingExtractionResult:
    """Outcome of one Docling extraction attempt."""

    canonical_document: CanonicalDocument | None = None
    docling_available: bool = False
    docling_used: bool = False
    disabled_reason: str | None = None
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    pages_attempted: int = 0
    pages_failed: int = 0


class DoclingExtractor:
    """Extract layout-aware blocks with Docling, falling back to OCR."""

    def __init__(self, settings: Any | None = None) -> None:
        self.settings = settings or get_settings()
        self.enabled = bool(
            getattr(self.settings, "document_intelligence_docling_enabled", False)
        )
        self.cache_dir = getattr(self.settings, "docling_model_cache_dir", None)
        self._docling_module: Any = None

    def _available(self) -> bool:
        """Docling is usable only when enabled, installed, and importable."""

        if not self.enabled:
            return False
        if self._docling_module is not None:
            return True
        try:
            import docling  # noqa: F401 - availability probe only

            self._docling_module = docling
            return True
        except Exception as exc:  # noqa: BLE001 - reported to caller
            logger.debug(
                "Docling is not available for layout extraction: %s", exc
            )
            self._docling_module = None
            return False

    def _disable_reason(self) -> str:
        if not self.enabled:
            return "Docling extraction is disabled by configuration."
        try:
            import docling  # noqa: F401
        except Exception as exc:  # noqa: BLE001
            return f"Docling is not installed: {exc}"
        return "Docling is unavailable for an unknown reason."

    def extract(
        self,
        file_path: str | Path,
        *,
        document_id: str,
        filename: str,
        mime_type: str,
        language_preference: str = "eng+hin",
        ocr_dpi: int = 200,
    ) -> DoclingExtractionResult:
        """Extract one document into a canonical document.

        When Docling is disabled or missing the returned result carries
        ``docling_used=False`` and no canonical document, so the caller
        can fall back to the standard pipeline unchanged.
        """

        result = DoclingExtractionResult()
        path = Path(file_path)

        if not self._available():
            result.disabled_reason = self._disable_reason()
            result.warnings.append(result.disabled_reason)
            return result

        result.docling_available = True

        try:
            from docling.document_converter import DocumentConverter
        except Exception as exc:  # noqa: BLE001
            result.disabled_reason = f"Docling could not be imported: {exc}"
            result.warnings.append(result.disabled_reason)
            return result

        converter = DocumentConverter()

        try:
            conversion = converter.convert(str(path))
        except Exception as exc:  # noqa: BLE001 - one document must not crash
            result.errors.append(
                f"Docling conversion failed for {path.name}."
            )
            logger.exception(
                "Docling conversion failed",
                extra={"document_id": document_id, "file": str(path)},
            )
            return result

        document = getattr(conversion, "document", None)
        if document is None:
            result.errors.append("Docling conversion produced no document.")
            return result

        result.docling_used = True

        doc_dict = self._document_dict(document)
        pages_data = self._pages_from_doc_dict(doc_dict)

        # Render pages with pymupdf so OCR fallback and page dimensions are
        # available even when Docling omits coordinates.
        page_dimensions: dict[int, tuple[float, float]] = {}
        pdf_doc = None
        try:
            import pymupdf  # imported here; already a project dependency

            pdf_doc = pymupdf.open(str(path))
            for index in range(len(pdf_doc)):
                page_number = index + 1
                page = pdf_doc.load_page(index)
                rect = page.rect
                page_dimensions[page_number] = (float(rect.width), float(rect.height))
        except Exception:
            result.warnings.append(
                "Page dimensions could not be read from the source file."
            )
            logger.exception(
                "Could not read source page dimensions",
                extra={"document_id": document_id, "file": str(path)},
            )

        canonical_pages: list[Page] = []
        canonical_tables: list[Table] = []
        warnings: list[str] = []
        errors: list[str] = []
        pages_failed = 0

        try:
            for page_index, page_data in enumerate(pages_data):
                page_number = page_index + 1
                dims = page_dimensions.get(page_number, (595.0, 842.0))
                width = dims[0] if dims[0] > 0 else 595.0
                height = dims[1] if dims[1] > 0 else 842.0
                result.pages_attempted += 1

                page_pixmap = None
                if pdf_doc is not None and 0 <= page_index < len(pdf_doc):
                    try:
                        page_pixmap = pdf_doc.load_page(page_index)
                    except Exception:
                        page_pixmap = None

                try:
                    page_blocks, page_tables, page_warnings = self._build_page(
                        page_data,
                        page_number=page_number,
                        width=width,
                        height=height,
                        language_preference=language_preference,
                        ocr_dpi=ocr_dpi,
                        page_pixmap=page_pixmap,
                        source_name=path.name,
                    )
                except Exception as exc:  # noqa: BLE001 - one page must not fail the document
                    pages_failed += 1
                    errors.append(f"Page {page_number} could not be parsed.")
                    logger.exception(
                        "Docling page parse failed",
                        extra={"document_id": document_id, "page": page_number},
                    )
                    canonical_pages.append(
                        Page(
                            page_number=page_number,
                            width=width,
                            height=height,
                            errors=[f"Page {page_number}: parse_failed"],
                        )
                    )
                    continue

                warnings.extend(page_warnings)
                canonical_pages.extend(page_blocks)
                canonical_tables.extend(page_tables)
        finally:
            if pdf_doc is not None:
                try:
                    pdf_doc.close()
                except Exception:
                    pass

        result.pages_failed = pages_failed
        canonical = CanonicalDocument(
            document_id=document_id,
            source=DocumentSource(
                filename=filename,
                mime_type=mime_type,
            ),
            document_metadata=DocumentMetadata(),
            pages=canonical_pages,
            tables=canonical_tables,
            extraction_warnings=warnings,
        )

        problems = canonical.validate()
        if problems:
            result.warnings.extend(problems)
            errors.extend(problems)

        result.canonical_document = canonical
        result.warnings = warnings
        result.errors = errors
        return result

    # ------------------------------------------------------------------
    # Docling document -> canonical building blocks
    # ------------------------------------------------------------------

    @staticmethod
    def _document_dict(document: Any) -> dict[str, Any]:
        """Best-effort dictionary view of a Docling document."""

        export = getattr(document, "export_to_dict", None)
        if callable(export):
            try:
                data = export()
                if isinstance(data, dict):
                    return data
            except Exception:  # noqa: BLE001
                pass
        return {}

    @staticmethod
    def _pages_from_doc_dict(doc_dict: dict[str, Any]) -> list[dict[str, Any]]:
        pages = doc_dict.get("pages") or doc_dict.get("page") or []
        if not isinstance(pages, list):
            return []
        return [p for p in pages if isinstance(p, dict)]

    def _build_page(
        self,
        page_data: dict[str, Any],
        *,
        page_number: int,
        width: float,
        height: float,
        language_preference: str,
        ocr_dpi: int,
        page_pixmap: Any,
        source_name: str,
    ) -> tuple[list[Page], list[Table], list[str]]:
        warnings: list[str] = []
        blocks: list[Block] = []
        tables: list[Table] = []

        page_blocks = page_data.get("blocks") or []
        if not isinstance(page_blocks, list):
            page_blocks = []

        reading_order = 0
        for item in page_blocks:
            if not isinstance(item, dict):
                continue
            block = self._block_from_item(
                item,
                page_number=page_number,
                reading_order=reading_order,
                width=width,
                height=height,
                language_preference=language_preference,
            )
            if block is not None:
                blocks.append(block)
                reading_order += 1

        # Tables are captured structurally from Docling when present.
        page_tables = page_data.get("tables") or []
        if isinstance(page_tables, list):
            for table_index, table_data in enumerate(page_tables):
                if not isinstance(table_data, dict):
                    continue
                table = self._table_from_dict(
                    table_data,
                    page_number=page_number,
                    reading_order=table_index,
                    language_preference=language_preference,
                )
                if table is not None:
                    tables.append(table)

        # Native text adequacy: when a page holds no usable text, fall back
        # to the existing OCR engine on the rendered page image.
        native_text = "\n".join(
            block.text_original for block in blocks if block.text_original
        ).strip()
        if (
            len(native_text) < _MIN_NATIVE_TEXT_CHARS
            and page_pixmap is not None
        ):
            try:
                rect = getattr(page_pixmap, "rect", None)
                if rect is not None:
                    width_px = rect.width * (ocr_dpi / 72.0)
                    height_px = rect.height * (ocr_dpi / 72.0)
                    if width_px * height_px > 40_000_000:
                        raise ValueError(f"Pixmap area exceeds safe limit: {width_px:.0f}x{height_px:.0f}")
                pix = page_pixmap.get_pixmap(
                    dpi=ocr_dpi,
                    colorspace=None,
                    alpha=False,
                )
                from PIL import Image
                import io

                image = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr = extract_image_object(
                    image,
                    language=language_preference,
                    source=f"{source_name}:page-{page_number}",
                )
                if ocr.text.strip() and len(ocr.text.strip()) >= _MIN_NATIVE_TEXT_CHARS:
                    blocks.append(
                        Block(
                            block_id=__import__("uuid").uuid4().hex,
                            block_type=BlockType.PARAGRAPH,
                            reading_order=reading_order,
                            text_original=ocr.text,
                            text_normalized=normalize_text(ocr.text),
                            language=_language_from_code(ocr.language or language_preference),
                            page_number=page_number,
                            source=ExtractionSource.OCR,
                            confidence=(
                                ocr.confidence / 100.0
                                if ocr.confidence is not None
                                else None
                            ),
                        )
                    )
                    warnings.append(
                        f"Page {page_number} had no usable native text and "
                        "was read with optical character recognition."
                    )
            except Exception as exc:  # noqa: BLE001 - OCR fallback is best effort
                warnings.append(f"Page {page_number} OCR fallback was not applied.")
                logger.debug(
                    "OCR fallback skipped for page %s: %s", page_number, exc
                )

        page = Page(
            page_number=page_number,
            width=width or 0.0,
            height=height or 0.0,
            blocks=blocks,
            extraction_method="native",
            warnings=warnings,
        )
        return [page], tables, warnings

    def _block_from_item(
        self,
        item: dict[str, Any],
        *,
        page_number: int,
        reading_order: int,
        width: float,
        height: float,
        language_preference: str,
    ) -> Block | None:
        text = item.get("text") or item.get("content") or ""
        if not isinstance(text, str):
            text = str(text) if text is not None else ""
        if not text.strip():
            return None

        label = str(item.get("type") or item.get("label") or "other")
        block_type = _DOCLING_BLOCK_TYPE_BY_NAME.get(
            label.lower(), BlockType.OTHER
        )

        bbox = self._bbox_from_item(item, width, height)
        language = _language_from_code(
            item.get("language") or language_preference or "en"
        )

        source = ExtractionSource.DOCLING
        confidence = None
        if item.get("confidence") is not None:
            try:
                confidence = float(item.get("confidence"))
                if not 0.0 <= confidence <= 1.0:
                    confidence = None
            except (TypeError, ValueError):
                confidence = None

        return Block(
            block_type=block_type,
            reading_order=reading_order,
            text_original=text,
            text_normalized=normalize_text(text),
            language=language,
            bbox=bbox,
            page_number=page_number,
            source=source,
            confidence=confidence,
        )

    def _table_from_dict(
        self,
        table_data: dict[str, Any],
        *,
        page_number: int,
        reading_order: int,
        language_preference: str,
    ) -> Table | None:
        rows = table_data.get("rows")
        if not isinstance(rows, int) or rows < 1:
            raw_cells = table_data.get("cells") or []
            rows = len(raw_cells) if isinstance(raw_cells, list) and raw_cells else 0
        columns = table_data.get("columns")
        if not isinstance(columns, int) or columns < 1:
            raw_cols = table_data.get("columns")
            if isinstance(raw_cols, (list, tuple)):
                columns = len(raw_cols)
            else:
                columns = 0
        if rows < 1 or columns < 1:
            return None

        cells_raw = table_data.get("cells") or []
        if not isinstance(cells_raw, list) or not cells_raw:
            return None

        cells: list[TableCell] = []
        for cell in cells_raw:
            if not isinstance(cell, dict):
                continue
            cells.append(
                TableCell(
                    row_index=int(cell.get("row_index", 0)),
                    column_index=int(cell.get("column_index", 0)),
                    row_span=int(cell.get("row_span", 1)),
                    column_span=int(cell.get("column_span", 1)),
                    text_original=str(cell.get("text") or ""),
                    text_normalized=normalize_text(str(cell.get("text") or "")),
                    language=_language_from_code(
                        cell.get("language") or language_preference or "en"
                    ),
                    source=ExtractionSource.DOCLING,
                )
            )

        if len(cells) != rows * columns:
            return None

        return Table(
            reading_order=reading_order,
            page_number=page_number,
            row_count=rows,
            column_count=columns,
            cells=cells,
            source=ExtractionSource.DOCLING,
        )

    @staticmethod
    def _bbox_from_item(
        item: dict[str, Any], width: float, height: float
    ) -> BoundingBox | None:
        bbox_raw = item.get("bbox") or item.get("bounding_box")
        if not isinstance(bbox_raw, dict):
            return None
        try:
            x0 = float(bbox_raw.get("x0", bbox_raw.get("x1", 0)))
            y0 = float(bbox_raw.get("y0", bbox_raw.get("y1", 0)))
            x1 = float(bbox_raw.get("x1", x0 + 1))
            y1 = float(bbox_raw.get("y1", y0 + 1))
        except (TypeError, ValueError):
            return None
        # Clamp to page dimensions; never fabricate beyond what was measured.
        x0 = max(0.0, min(x0, width))
        y0 = max(0.0, min(y0, height))
        x1 = max(x0, min(x1, width))
        y1 = max(y0, min(y1, height))
        if x1 <= x0 or y1 <= y0:
            return None
        return BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1)


def _language_from_code(code: str) -> Language:
    mapping = {
        "en": Language.ENGLISH,
        "hi": Language.HINDI,
        "mixed": Language.MIXED,
        "unknown": Language.UNKNOWN,
    }
    return mapping.get(str(code).lower(), Language.UNKNOWN)


__all__ = ["DoclingExtractor", "DoclingExtractionResult"]
