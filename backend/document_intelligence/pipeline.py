from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Optional

from backend.documents.language_detector import detect_language
from backend.documents.processor import (
    EXTRACTION_FAILED,
    EXTRACTION_NATIVE,
    EXTRACTION_OCR,
    process_document,
)
from backend.documents.validator import validate_document_file
from backend.document_intelligence.quality_assessor import QualityAssessor
from backend.document_intelligence.schemas import (
    DocExtractionRequest,
    DocExtractionResult,
    Language,
    PageExtraction,
    PageQuality,
    ProcessingStatus,
)

logger = logging.getLogger(__name__)

DEFAULT_OCR_LANGUAGE = "eng+hin"

LOW_OCR_CONFIDENCE = 50

_LANGUAGE_BY_CODE = {
    "hi": Language.HINDI,
    "en": Language.ENGLISH,
    "mixed": Language.MIXED,
}


def _detect_language(text: str) -> Language:
    """Name the language of the text.

    The detector counts scripts. It reports no confidence, because it
    has none to report, and it says that it does not know when the
    text is too short to tell.
    """

    detected = detect_language(text)

    if detected is None:
        return Language.UNKNOWN

    return _LANGUAGE_BY_CODE.get(detected, Language.UNKNOWN)


def _page_quality(
    text: str,
    ocr_confidence: float | None,
    error_category: str,
) -> PageQuality:
    """Say how good the text of one page is.

    The scale is deliberately small. A page that was read and holds
    readable text is good, a page that was read with a low confidence
    is low, a page that was read but held nothing is empty, and a page
    that could not be read at all has failed.
    """

    if error_category:
        return PageQuality.FAILED

    if not text.strip():
        return PageQuality.EMPTY

    if (
        ocr_confidence is not None
        and ocr_confidence < LOW_OCR_CONFIDENCE
    ):
        return PageQuality.LOW

    return PageQuality.GOOD


class DocumentIntelligencePipeline:
    """Read a document and report the text, the pages and the language."""

    def __init__(self, *, max_pages: Optional[int] = None) -> None:
        self.max_pages = max_pages
        self.quality_assessor = QualityAssessor()

    def process_file(
        self,
        request: DocExtractionRequest,
    ) -> DocExtractionResult:
        """Read one document.

        A file that is missing raises ``FileNotFoundError`` and a file
        that is not a supported document raises ``ValueError``. Both are
        reported by the caller as a document that could not be
        processed.
        """

        started = time.perf_counter()
        path = Path(request.storage_path).resolve()
        from backend.documents.storage import STORAGE_DIR, check_storage_containment
        try:
            check_storage_containment(path, STORAGE_DIR)
        except ValueError:
            import tempfile
            check_storage_containment(path, Path(tempfile.gettempdir()))

        # The name of a file is not proof of what it holds. The stored
        # file is checked against the type it claims to be.
        validate_document_file(path, mime_type=request.mime_type)

        max_pages = (
            self.max_pages if self.max_pages is not None else request.max_pages
        )

        extracted = process_document(
            path,
            language=request.language_preference or DEFAULT_OCR_LANGUAGE,
            ocr_dpi=request.ocr_dpi,
            max_pages=max_pages,
        )

        language = _detect_language(extracted.text)
        quality = self.quality_assessor.assess(
            extracted.text,
            ocr_confidence=extracted.ocr_confidence,
        )
        pages = self._build_pages(extracted)
        quality.metrics.update(self._page_metrics(extracted, pages, language))

        warnings = self._build_warnings(extracted, quality, pages)
        errors = self._build_errors(pages)

        status = self._status(extracted, pages, quality)
        safe_text = extracted.text if (extracted.text and extracted.text.strip()) else extracted.raw_text

        result = DocExtractionResult(
            document_id=request.document_id,
            status=status,
            language=language,
            extraction_method=extracted.extraction_method,
            text=safe_text,
            normalized_text=safe_text,
            raw_text=extracted.raw_text,
            pages=pages,
            page_count=extracted.page_count,
            total_pages=extracted.total_pages,
            ocr_confidence=extracted.ocr_confidence,
            ocr_word_count=extracted.ocr_word_count,
            needs_review=(
                extracted.needs_review
                or not quality.is_acceptable
                or status is not ProcessingStatus.COMPLETED
            ),
            quality_status=quality.status,
            quality_metrics=quality.metrics,
            quality_issues=list(quality.issues),
            truncated=extracted.truncated,
            warnings=warnings,
            errors=errors,
            metadata=self._build_metadata(request, extracted, language),
            processing_time_ms=int((time.perf_counter() - started) * 1000),
        )

        return result

    @staticmethod
    def _page_metrics(extracted, pages, language: Language) -> dict:
        usable_pages = sum(bool(page.text.strip()) for page in pages)
        failed_pages = sum(page.quality_status == PageQuality.FAILED for page in pages)
        empty_pages = sum(page.quality_status == PageQuality.EMPTY for page in pages)
        native_pages = sum(page.extraction_method == EXTRACTION_NATIVE for page in pages)
        ocr_pages = sum(page.is_ocr for page in pages)
        denominator = extracted.total_pages or extracted.page_count
        metrics = {
            "processed_page_count": len(pages),
            "total_page_count": extracted.total_pages,
            "usable_page_count": usable_pages,
            "empty_page_count": empty_pages,
            "ocr_failure_page_count": failed_pages,
            "native_text_page_count": native_pages,
            "ocr_page_count": ocr_pages,
            "language_detection": language.value,
            "truncated": bool(extracted.truncated),
        }
        if denominator:
            metrics["usable_page_percentage"] = round(usable_pages * 100 / denominator, 2)
        observed_confidences = [
            page.ocr_confidence
            for page in pages
            if page.ocr_confidence is not None
        ]
        if observed_confidences:
            metrics["ocr_confidence_min"] = min(observed_confidences)
            metrics["ocr_confidence_max"] = max(observed_confidences)
            metrics["ocr_confidence_page_count"] = len(observed_confidences)
        return metrics

    @staticmethod
    def _build_pages(extracted) -> list[PageExtraction]:
        """Build one record per page, in the order of the pages.

        The text of a page is kept with the way the page was read, so
        that a reader of the result can tell which pages came from the
        text layer of the file and which came from optical character
        recognition.
        """

        pages: list[PageExtraction] = []

        methods = extracted.page_methods or ()
        errors = extracted.page_errors or ()
        confidences = extracted.page_ocr_confidences or ()
        word_counts = extracted.page_word_counts or ()
        raw_texts = extracted.raw_page_texts or ()

        for index, page_text in enumerate(extracted.page_texts):
            page_number = index + 1

            method = (
                methods[index]
                if index < len(methods)
                else EXTRACTION_NATIVE
            )

            error_category = (
                errors[index] if index < len(errors) else ""
            )

            confidence = (
                confidences[index]
                if index < len(confidences)
                else None
            )

            word_count = (
                word_counts[index]
                if index < len(word_counts)
                else 0
            )

            source_text = (
                raw_texts[index]
                if index < len(raw_texts)
                else page_text
            )

            page_warnings: list[str] = []
            page_errors: list[str] = []

            if error_category:
                page_errors.append(error_category)
            elif not page_text.strip():
                page_warnings.append(
                    f"Page {page_number} produced no text."
                )
            elif (
                confidence is not None
                and confidence < LOW_OCR_CONFIDENCE
            ):
                page_warnings.append(
                    f"The optical character recognition confidence of page "
                    f"{page_number} is low ({confidence})."
                )

            pages.append(
                PageExtraction(
                    page_number=page_number,
                    text=page_text,
                    char_count=len(page_text),
                    is_ocr=method == EXTRACTION_OCR,
                    source_text=source_text,
                    extraction_method=method,
                    ocr_confidence=confidence,
                    word_count=word_count,
                    quality_status=_page_quality(
                        page_text,
                        confidence,
                        error_category,
                    ),
                    language=_detect_language(page_text),
                    warnings=page_warnings,
                    errors=page_errors,
                )
            )

        return pages

    @staticmethod
    def _build_errors(pages: list[PageExtraction]) -> list[str]:
        """Report the pages that could not be read.

        The category is reported, never the message of the underlying
        error, because that message can name a path on the server.
        """

        errors: list[str] = []

        for page in pages:
            for error in page.errors:
                errors.append(f"Page {page.page_number}: {error}")

        return errors

    @staticmethod
    def _build_warnings(extracted, quality, pages) -> list[str]:
        warnings: list[str] = []

        if not extracted.text.strip():
            warnings.append("No text could be read from the document.")

        if extracted.extraction_method in {"ocr", "hybrid"}:
            warnings.append(
                "Part of the document was read with optical character "
                "recognition."
            )

        if (
            extracted.ocr_confidence is not None
            and extracted.ocr_confidence < LOW_OCR_CONFIDENCE
        ):
            warnings.append(
                "The optical character recognition confidence is low "
                f"({extracted.ocr_confidence})."
            )

        if extracted.truncated:
            warnings.append(
                "Only the first pages of the document were read. The "
                "document is longer than the allowed number of pages."
            )

        empty_pages = [
            page.page_number
            for page in pages
            if page.quality_status == PageQuality.EMPTY
        ]

        if empty_pages:
            warnings.append(
                "The following pages produced no text: "
                f"{', '.join(str(number) for number in empty_pages)}."
            )

        for issue in quality.issues:
            warnings.append(issue)

        return warnings

    @staticmethod
    def _status(
        extracted,
        pages: list[PageExtraction],
        quality,
    ) -> ProcessingStatus:
        """Say how much of the document was actually read.

        A document whose required content was not extracted is never
        reported as successfully processed.
        """

        if not extracted.text.strip():
            return ProcessingStatus.FAILED

        if extracted.truncated:
            return ProcessingStatus.PARTIAL

        if pages and all(
            page.extraction_method == EXTRACTION_FAILED for page in pages
        ):
            return ProcessingStatus.FAILED

        failed_pages = [
            page
            for page in pages
            if page.extraction_method == EXTRACTION_FAILED
        ]

        empty_pages = [
            page
            for page in pages
            if page.quality_status == PageQuality.EMPTY
        ]

        if failed_pages or empty_pages:
            return ProcessingStatus.PARTIAL

        if not quality.is_acceptable:
            return ProcessingStatus.LOW_QUALITY

        return ProcessingStatus.COMPLETED

    @staticmethod
    def _build_metadata(
        request: DocExtractionRequest,
        extracted,
        language: Language,
    ) -> dict:
        """Keep what is known about the file and the document itself.

        The metadata is kept in a flat shape so that a reader of the
        result does not have to know the shape of a particular document
        format. A value that was not measured is left out rather than
        filled in.
        """

        metadata: dict = {
            "filename": request.filename,
            "mimeType": request.mime_type,
            "fileSize": request.file_size,
            "pageCount": extracted.page_count,
            "totalPages": extracted.total_pages,
            "processingStage": "extraction_complete",
            "extractionSource": extracted.extraction_method,
            "ocrStatus": (
                "not_required"
                if extracted.extraction_method == EXTRACTION_NATIVE
                else "applied"
            ),
            "normalizationStatus": "applied",
            "detectedLanguage": language.value,
        }

        if extracted.ocr_confidence is not None:
            metadata["ocrConfidence"] = extracted.ocr_confidence

        if extracted.truncated:
            metadata["truncated"] = True

        if extracted.metadata:
            for key, value in extracted.metadata.items():
                if value:
                    metadata[key] = value

        return metadata


__all__ = ["DEFAULT_OCR_LANGUAGE", "DocumentIntelligencePipeline"]
