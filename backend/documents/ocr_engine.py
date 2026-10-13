
from dataclasses import dataclass
from pathlib import Path
import io

import pymupdf
import pytesseract
from PIL import Image, ImageOps, UnidentifiedImageError
from pytesseract import Output


TESSERACT_PATH = Path(
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

pytesseract.pytesseract.tesseract_cmd = str(TESSERACT_PATH)


SUPPORTED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}
SUPPORTED_LANGUAGES = {"eng", "hin", "eng+hin"}


@dataclass(frozen=True)
class OCRResult:
    text: str
    confidence: float
    word_count: int
    language: str
    source: str


def _validate_language(language: str) -> None:
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError("Language must be eng, hin, or eng+hin")


def _calculate_confidence(data: dict) -> tuple[float, int]:
    scores = []

    for value, confidence in zip(data["text"], data["conf"]):
        if not str(value).strip():
            continue

        try:
            score = float(confidence)
        except (TypeError, ValueError):
            continue

        # Tesseract uses negative values for invalid confidence entries.
        if score >= 0:
            scores.append(score)

    if not scores:
        return 0.0, 0

    return round(sum(scores) / len(scores), 2), len(scores)


def _ocr_image(
    image: Image.Image,
    language: str,
    source: str,
) -> OCRResult:
    _validate_language(language)

    processed = ImageOps.exif_transpose(image)
    processed = ImageOps.grayscale(processed)

    data = pytesseract.image_to_data(
        processed,
        lang=language,
        config="--psm 3",
        output_type=Output.DICT,
    )

    text = pytesseract.image_to_string(
        processed,
        lang=language,
        config="--psm 3",
    ).strip()

    confidence, word_count = _calculate_confidence(data)

    return OCRResult(
        text=text,
        confidence=confidence,
        word_count=word_count,
        language=language,
        source=source,
    )


def extract_image_object(
    image: Image.Image,
    language: str = "eng+hin",
    source: str = "in-memory-image",
) -> OCRResult:
    """Extract text and confidence from an in-memory PIL image."""
    if not isinstance(image, Image.Image):
        raise TypeError("image must be a PIL Image.Image instance")

    return _ocr_image(image, language, source)


def extract_image_text(
    file_path: str | Path,
    language: str = "eng+hin",
) -> OCRResult:
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError("Image file not found")

    if path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
        raise ValueError("Only PNG, JPG, and JPEG images are supported")

    _validate_language(language)

    try:
        with Image.open(path) as image:
            image.load()
            return extract_image_object(
                image,
                language=language,
                source=path.name,
            )
    except UnidentifiedImageError as exc:
        raise ValueError(
            "The image file is invalid or corrupted"
        ) from exc


def extract_scanned_pdf_text(
    file_path: str | Path,
    language: str = "eng+hin",
    dpi: int = 200,
) -> OCRResult:
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError("PDF file not found")

    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported")

    if not 100 <= dpi <= 300:
        raise ValueError("DPI must be between 100 and 300")

    _validate_language(language)

    page_texts = []
    page_scores = []
    total_words = 0

    try:
        with pymupdf.open(path) as document:
            if document.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported")

            if len(document) == 0:
                raise ValueError("PDF contains no pages")

            for page_number in range(1, document.page_count + 1):
                page = document.load_page(page_number - 1)

                pixmap = page.get_pixmap(
                    dpi=dpi,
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

                page_texts.append(result.text)

                if result.word_count:
                    page_scores.append(
                        (result.confidence, result.word_count)
                    )
                    total_words += result.word_count

    except pymupdf.FileDataError as exc:
        raise ValueError(
            "The PDF file is invalid or corrupted"
        ) from exc

    weighted_confidence = (
        sum(score * count for score, count in page_scores)
        / total_words
        if total_words
        else 0.0
    )

    return OCRResult(
        text="\n\n".join(page_texts).strip(),
        confidence=round(weighted_confidence, 2),
        word_count=total_words,
        language=language,
        source=path.name,
    )
