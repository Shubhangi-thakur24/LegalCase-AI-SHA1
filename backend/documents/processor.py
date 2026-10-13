
from dataclasses import dataclass
from pathlib import Path
import io

import pymupdf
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

SUPPORTED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".txt",
    ".png",
    ".jpg",
    ".jpeg",
}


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


def process_document(
    file_path: str | Path,
    language: str = "eng+hin",
    ocr_dpi: int = 200,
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

    if extension == ".pdf":
        return _process_pdf(path, language, ocr_dpi)

    if extension == ".docx":
        text = normalize_text(extract_docx_text(path))

        return DocumentProcessingResult(
            text=text,
            filename=path.name,
            file_type=extension,
            page_count=None,
            extraction_method="native",
            ocr_confidence=None,
            ocr_word_count=0,
            needs_review=not bool(text.strip()),
        )

    if extension == ".txt":
        text = normalize_text(extract_txt_text(path))

        return DocumentProcessingResult(
            text=text,
            filename=path.name,
            file_type=extension,
            page_count=None,
            extraction_method="native",
            ocr_confidence=None,
            ocr_word_count=0,
            needs_review=not bool(text.strip()),
        )

    result = extract_image_text(path, language=language)
    normalized_text = normalize_text(result.text)

    return DocumentProcessingResult(
        text=normalized_text,
        filename=path.name,
        file_type=extension,
        page_count=1,
        extraction_method="ocr",
        ocr_confidence=result.confidence,
        ocr_word_count=result.word_count,
        needs_review=(
            not bool(result.text.strip())
            or result.confidence < 50
        ),
    )


def _process_pdf(
    path: Path,
    language: str,
    ocr_dpi: int,
) -> DocumentProcessingResult:
    native_result = extract_pdf_text(path)
    page_texts = list(native_result.page_texts)

    ocr_scores: list[tuple[float, int]] = []
    ocr_word_count = 0

    if native_result.pages_without_text:
        with pymupdf.open(path) as pdf:
            if pdf.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported")

            for page_number in native_result.pages_without_text:
                page = pdf.load_page(page_number - 1)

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

                page_texts[page_number - 1] = result.text

                if result.word_count > 0:
                    ocr_scores.append(
                        (result.confidence, result.word_count)
                    )
                    ocr_word_count += result.word_count

    text = normalize_text("\n\n".join(page_texts).strip())

    if native_result.pages_without_text:
        extraction_method = (
            "hybrid"
            if native_result.pages_with_text > 0
            else "ocr"
        )
    else:
        extraction_method = "native"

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
        filename=path.name,
        file_type=".pdf",
        page_count=native_result.page_count,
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
        pages_with_text=native_result.pages_with_text,
        pages_without_text=native_result.pages_without_text,
    )
