
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from backend.documents.ocr_engine import (
    SUPPORTED_LANGUAGES,
    _calculate_confidence,
    _validate_language,
    extract_image_text,
    extract_scanned_pdf_text,
)



def test_missing_image_raises_error(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        extract_image_text(tmp_path / "missing.png")


def test_wrong_image_extension_raises_error(tmp_path: Path):
    path = tmp_path / "document.txt"
    path.write_text("sample", encoding="utf-8")

    with pytest.raises(ValueError, match="Only PNG, JPG, and JPEG"):
        extract_image_text(path)



def test_extract_english_image_text(tmp_path: Path):
    path = tmp_path / "english_sample.png"

    image = Image.new("RGB", (1200, 200), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 50), "HIGH COURT CASE TEST 2026", fill="black")
    image.save(path)

    result = extract_image_text(path, language="eng")

    assert "HIGH" in result.text.upper()
    assert result.word_count > 0
    assert 0 <= result.confidence <= 100
    assert result.language == "eng"
    assert result.source == path.name


def test_extract_scanned_pdf_text(tmp_path: Path):
    import pymupdf

    path = tmp_path / "scanned_sample.pdf"

    # Create a page containing text, then render it to an image.
    with pymupdf.open() as document:
        page = document.new_page(width=600, height=300)
        page.insert_text(
            (50, 100),
            "HIGH COURT CASE TEST 2026",
            fontsize=24,
        )
        document.save(path)

    with pymupdf.open(path) as source:
        pixmap = source[0].get_pixmap(dpi=150)

    image = Image.frombytes(
        "RGB",
        (pixmap.width, pixmap.height),
        pixmap.samples,
    )

    # Replace the PDF's text page with an image-only page.
    with pymupdf.open() as document:
        page = document.new_page(width=600, height=300)
        page.insert_image(
            page.rect,
            stream=_image_to_png(image),
        )
        document.save(path, garbage=4, deflate=True)

    result = extract_scanned_pdf_text(
        path,
        language="eng",
        dpi=150,
    )

    assert "HIGH" in result.text.upper()
    assert result.word_count > 0
    assert 0 <= result.confidence <= 100


def _image_to_png(image: Image.Image) -> bytes:
    from io import BytesIO

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()




@pytest.mark.parametrize(
    "language",
    ["eng", "hin", "eng+hin"],
)
def test_supported_ocr_languages(language: str):
    assert language in SUPPORTED_LANGUAGES
    _validate_language(language)


@pytest.mark.parametrize(
    "language",
    ["fra", "invalid", "", "eng,hin"],
)
def test_unsupported_ocr_language_raises_error(language: str):
    with pytest.raises(ValueError):
        _validate_language(language)



def test_confidence_averages_valid_word_scores():
    data = {
        "text": ["court", "judgment"],
        "conf": ["80", "100"],
    }

    confidence, word_count = _calculate_confidence(data)

    assert confidence == pytest.approx(90.0)
    assert word_count == 2


def test_confidence_ignores_invalid_scores():
    data = {
        "text": ["court", "judgment", "appeal"],
        "conf": ["80", "-1", "invalid"],
    }

    confidence, word_count = _calculate_confidence(data)

    assert confidence == pytest.approx(80.0)
    assert word_count == 1


def test_confidence_returns_zero_when_no_valid_words():
    data = {
        "text": ["", "   ", "court"],
        "conf": ["90", "85", "-1"],
    }

    confidence, word_count = _calculate_confidence(data)

    assert confidence == 0.0
    assert word_count == 0
