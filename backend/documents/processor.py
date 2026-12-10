import logging
from dataclasses import dataclass
from pathlib import Path
import io

import pymupdf
import pytesseract
from PIL import Image

from backend.documents.document_text_extractor import (
    extract_docx_text,
    extract_txt_text,
)
from backend.documents.ocr_engine import (
    SUPPORTED_LANGUAGES,
    extract_image_object,
    extract_image_text,
)
from backend.documents.text_extractor import extract_pdf_text

from backend.documents.normalizer import normalize_text

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".png",
    ".jpg",
    ".jpeg",
}

# A page whose native text is shorter than this is treated as an image
# page. A scanned page that the parser can still read leaves a few
# stray characters behind, and those characters must not be allowed to
# stop the page from being read with optical character recognition.
MIN_NATIVE_TEXT_CHARS = 10

# How a page was read.
EXTRACTION_NATIVE = "native"
EXTRACTION_OCR = "ocr"
EXTRACTION_FAILED = "failed"

# Why a page could not be read. The category is kept in the result so
# that a failure can be counted and reported without keeping the text
# of the exception, which may name a path on the server.
OCR_FAILURE_TIMEOUT = "ocr_timeout"
OCR_FAILURE_UNAVAILABLE = "ocr_unavailable"
OCR_FAILURE_LANGUAGE_PACK = "ocr_language_pack_missing"
OCR_FAILURE_FAILED = "ocr_failed"
OCR_FAILURE_EMPTY = "ocr_empty_result"


@dataclass(frozen=True)
class DocumentProcessingResult:
    text: str
    filename: str
    file_type: str
    page_count: int | None
    extraction_method: str
    ocr_confidence: float | None
    ocr_word_count: int
    needs_review: bool
    metadata: dict[str, str | None] | None = None
    pages_with_text: int | None = None
    pages_without_text: tuple[int, ...] = ()
    page_texts: tuple[str, ...] = ()
    total_pages: int | None = None
    truncated: bool = False
    # The text as it was found in the file, before normalization. It is
    # kept beside the normalized text so that the normalized text can
    # be traced back to what was actually read.
    raw_text: str = ""
    raw_page_texts: tuple[str, ...] = ()
    # How each page was read, in page order.
    page_methods: tuple[str, ...] = ()
    page_errors: tuple[str, ...] = ()
    page_ocr_confidences: tuple[float | None, ...] = ()
    page_word_counts: tuple[int, ...] = ()


def _ocr_failure_category(exc: Exception) -> str:
    """Name the reason a page could not be read.

    The category never carries the message of the exception. The
    message can name a path on the server, and the category is enough
    to tell a missing language pack from a timeout.
    """

    if isinstance(exc, TimeoutError):
        return OCR_FAILURE_TIMEOUT

    if isinstance(
        exc,
        (
            pytesseract.TesseractNotFoundError,
            pytesseract.TesseractError,
        ),
    ):
        message = str(exc).lower()

        if "failed loading language" in message or "no such file" in message:
            return OCR_FAILURE_LANGUAGE_PACK

        return OCR_FAILURE_UNAVAILABLE

    return OCR_FAILURE_FAILED


def process_document(
    file_path: str | Path,
    language: str = "eng+hin",
    ocr_dpi: int = 200,
    max_pages: int | None = None,
) -> DocumentProcessingResult:
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError("Document file not found")

    extension = path.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported document type")

    if language not in SUPPORTED_LANGUAGES:
        raise ValueError("Language must be eng, hin, or eng+hin")

    if not 100 <= ocr_dpi <= 300:
        raise ValueError("DPI must be between 100 and 300")

    if max_pages is not None and (
        isinstance(max_pages, bool)
        or not isinstance(max_pages, int)
        or max_pages < 1
    ):
        raise ValueError("max_pages must be a positive number")

    if extension == ".pdf":
        return _process_pdf(path, language, ocr_dpi, max_pages)

    if extension == ".docx":
        raw_text = extract_docx_text(path)
        text = normalize_text(raw_text)

        return DocumentProcessingResult(
            text=text,
            raw_text=raw_text,
            filename=path.name,
            file_type=extension,
            page_count=None,
            extraction_method=EXTRACTION_NATIVE,
            ocr_confidence=None,
            ocr_word_count=0,
            needs_review=not bool(text.strip()),
        )

    if extension == ".txt":
        raw_text = extract_txt_text(path)
        text = normalize_text(raw_text)

        return DocumentProcessingResult(
            text=text,
            raw_text=raw_text,
            filename=path.name,
            file_type=extension,
            page_count=None,
            extraction_method=EXTRACTION_NATIVE,
            ocr_confidence=None,
            ocr_word_count=0,
            needs_review=not bool(text.strip()),
        )

    result = extract_image_text(path, language=language)
    raw_text = result.text
    normalized_text = normalize_text(raw_text)

    return DocumentProcessingResult(
        text=normalized_text,
        raw_text=raw_text,
        filename=path.name,
        file_type=extension,
        page_count=1,
        extraction_method=EXTRACTION_OCR,
        ocr_confidence=result.confidence,
        ocr_word_count=result.word_count,
        needs_review=(
            not bool(normalized_text.strip())
            or result.confidence < 50
        ),
        page_texts=(normalized_text,),
        raw_page_texts=(raw_text,),
        page_methods=(EXTRACTION_OCR,),
        page_errors=("",),
        page_ocr_confidences=(result.confidence,),
        page_word_counts=(result.word_count,),
        total_pages=1,
    )


def _process_pdf(
    path: Path,
    language: str,
    ocr_dpi: int,
    max_pages: int | None = None,
) -> DocumentProcessingResult:
    native_result = extract_pdf_text(path, max_pages=max_pages)
    total_pages = native_result.page_count
    truncated = False

    # The native extraction is the source text of the pages that carry
    # a text layer.
    raw_page_texts = list(native_result.page_texts)

    # A document longer than the allowed number of pages is read up to
    # that limit. The result says that the rest was not read.
    if max_pages is not None and total_pages > max_pages:
        raw_page_texts = raw_page_texts[:max_pages]
        truncated = True

    page_texts = [normalize_text(text) for text in raw_page_texts]

    page_methods = [EXTRACTION_NATIVE] * len(page_texts)
    page_errors = [""] * len(page_texts)
    page_ocr_confidences: list[float | None] = [None] * len(page_texts)
    page_word_counts = [0] * len(page_texts)

    # A page with too little native text is an image page and is read
    # with optical character recognition.
    pages_without_text = [
        page_number
        for page_number, text in enumerate(page_texts, start=1)
        if len(text.strip()) < MIN_NATIVE_TEXT_CHARS
    ]

    pages_with_text = len(page_texts) - len(pages_without_text)

    ocr_scores: list[tuple[float, int]] = []
    ocr_word_count = 0

    if pages_without_text:
        with pymupdf.open(path) as pdf:
            if pdf.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported")

            for page_number in pages_without_text:
                native_page_text = raw_page_texts[page_number - 1]
                try:
                    page = pdf.load_page(page_number - 1)
                    rect = page.rect
                    width_px = rect.width * (ocr_dpi / 72.0)
                    height_px = rect.height * (ocr_dpi / 72.0)
                    if width_px * height_px > 40_000_000:
                        raise ValueError(f"Page {page_number} pixmap dimensions ({width_px:.0f}x{height_px:.0f}) exceed safe limit")

                    pixmap = page.get_pixmap(
                        dpi=ocr_dpi,
                        colorspace=pymupdf.csGRAY,
                        alpha=False,
                    )

                    with Image.open(
                        io.BytesIO(pixmap.tobytes("png"))
                    ) as image:
                        result = extract_image_object(
                            image,
                            language=language,
                            source=f"{path.name}:page-{page_number}",
                        )

                except Exception as exc:  # noqa: BLE001 - one page must
                    # not stop the rest of the document from being read.
                    category = _ocr_failure_category(exc)

                    # Never silently discard extracted content: if native text was present, keep it.
                    if native_page_text.strip():
                        page_methods[page_number - 1] = EXTRACTION_NATIVE
                        page_errors[page_number - 1] = f"{category}_preserved_native"
                    else:
                        page_methods[page_number - 1] = EXTRACTION_FAILED
                        page_errors[page_number - 1] = category

                    logger.warning(
                        "A page could not be read with optical character "
                        "recognition.",
                        extra={
                            "operation": "document_extraction",
                            "stage": "ocr",
                            "error_category": category,
                            "page_number": page_number,
                            "source_file": path.name,
                        },
                    )
                    continue

                # Never silently discard extracted content:
                ocr_text = result.text.strip()
                if ocr_text:
                    if native_page_text.strip() and native_page_text.strip() not in ocr_text:
                        combined_raw = f"{ocr_text}\n{native_page_text.strip()}"
                    else:
                        combined_raw = ocr_text

                    raw_page_texts[page_number - 1] = combined_raw
                    page_texts[page_number - 1] = normalize_text(combined_raw)
                    page_methods[page_number - 1] = EXTRACTION_OCR
                    page_ocr_confidences[page_number - 1] = result.confidence
                    page_word_counts[page_number - 1] = result.word_count

                    if result.word_count > 0:
                        ocr_scores.append(
                            (result.confidence, result.word_count)
                        )
                        ocr_word_count += result.word_count
                else:
                    # OCR produced no text: preserve native text if present
                    if native_page_text.strip():
                        raw_page_texts[page_number - 1] = native_page_text
                        page_texts[page_number - 1] = normalize_text(native_page_text)
                        page_methods[page_number - 1] = EXTRACTION_NATIVE
                    else:
                        raw_page_texts[page_number - 1] = ""
                        page_texts[page_number - 1] = ""
                        page_methods[page_number - 1] = EXTRACTION_FAILED
                        page_errors[page_number - 1] = OCR_FAILURE_EMPTY
                        page_ocr_confidences[page_number - 1] = 0.0
                        page_word_counts[page_number - 1] = 0
                        logger.warning(
                            "OCR returned no text for a page.",
                            extra={
                                "operation": "document_extraction",
                                "stage": "ocr",
                                "error_category": OCR_FAILURE_EMPTY,
                                "page_number": page_number,
                                "source_file": path.name,
                            },
                        )

    text = normalize_text("\n\n".join(page_texts).strip())
    raw_text = "\n\n".join(raw_page_texts).strip()

    ocr_pages = [
        page_number
        for page_number, method in enumerate(page_methods, start=1)
        if method == EXTRACTION_OCR
    ]

    if ocr_pages:
        extraction_method = (
            "hybrid"
            if pages_with_text > 0
            else "ocr"
        )
    else:
        extraction_method = EXTRACTION_NATIVE

    total_ocr_words = sum(
        count for _, count in ocr_scores
    )

    ocr_confidence = (
        round(
            sum(
                score * count
                for score, count in ocr_scores
            )
            / total_ocr_words,
            2,
        )
        if total_ocr_words
        else None
    )

    return DocumentProcessingResult(
        text=text,
        raw_text=raw_text,
        filename=path.name,
        file_type=".pdf",
        page_count=len(page_texts),
        extraction_method=extraction_method,
        ocr_confidence=ocr_confidence,
        ocr_word_count=ocr_word_count,
        needs_review=(
            not bool(text)
            or (
                ocr_confidence is not None
                and ocr_confidence < 50
            )
        ),
        metadata=native_result.metadata,
        pages_with_text=pages_with_text,
        pages_without_text=tuple(pages_without_text),
        page_texts=tuple(page_texts),
        raw_page_texts=tuple(raw_page_texts),
        page_methods=tuple(page_methods),
        page_errors=tuple(page_errors),
        page_ocr_confidences=tuple(page_ocr_confidences),
        page_word_counts=tuple(page_word_counts),
        total_pages=total_pages,
        truncated=truncated,
    )
