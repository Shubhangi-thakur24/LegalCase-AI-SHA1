from pathlib import Path

import pymupdf
import pytest
from docx import Document
from PIL import Image, ImageDraw

from backend.documents.processor import process_document


def test_process_txt(tmp_path: Path):
    path = tmp_path / "legal.txt"
    path.write_text("Legal document TEST-2026", encoding="utf-8")

    result = process_document(path)

    assert result.text == "Legal document TEST-2026"
    assert result.file_type == ".txt"
    assert result.extraction_method == "native"
    assert result.ocr_confidence is None


def test_process_docx(tmp_path: Path):
    path = tmp_path / "legal.docx"
    document = Document()
    document.add_paragraph("High Court TEST-2026")
    document.save(str(path))

    result = process_document(path)

    assert "TEST-2026" in result.text
    assert result.extraction_method == "native"


def test_process_native_pdf(tmp_path: Path):
    path = tmp_path / "native.pdf"

    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((72, 72), "High Court TEST-2026")
        document.save(str(path))

    result = process_document(path)

    assert "TEST-2026" in result.text
    assert result.page_count == 1
    assert result.extraction_method == "native"


def test_process_image(tmp_path: Path):
    path = tmp_path / "legal.png"
    image = Image.new("RGB", (1200, 200), "white")
    ImageDraw.Draw(image).text(
        (30, 50),
        "HIGH COURT CASE TEST 2026",
        fill="black",
    )
    image.save(path)

    result = process_document(path, language="eng")

    assert "HIGH" in result.text.upper()
    assert result.extraction_method == "ocr"
    assert result.ocr_confidence is not None


def test_missing_file(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        process_document(tmp_path / "missing.pdf")


def test_unsupported_extension(tmp_path: Path):
    path = tmp_path / "document.exe"
    path.write_text("test", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported document type"):
        process_document(path)


def test_process_native_pdf_preserves_metadata(tmp_path: Path):
    path = tmp_path / "metadata.pdf"

    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((72, 72), "High Court Judgment")
        document.set_metadata(
            {
                "title": "Sample Judgment",
                "author": "High Court",
                "subject": "Civil Appeal",
            }
        )
        document.save(path)

    result = process_document(path)

    assert result.metadata is not None
    assert result.metadata["title"] == "Sample Judgment"
    assert result.metadata["author"] == "High Court"
    assert result.metadata["subject"] == "Civil Appeal"
    assert result.pages_with_text == 1
    assert result.pages_without_text == ()


def test_process_mixed_pdf_preserves_page_order(tmp_path: Path):
    path = tmp_path / "mixed.pdf"

    with pymupdf.open() as document:
        first_page = document.new_page()
        first_page.insert_text((72, 72), "NATIVE_PAGE_MARKER")

        document.new_page()  # Blank page; should be routed to OCR.

        third_page = document.new_page()
        third_page.insert_text((72, 72), "FINAL_NATIVE_PAGE_MARKER")

        document.save(path)

    result = process_document(path, language="eng")

    assert result.page_count == 3
    assert result.extraction_method == "hybrid"
    assert "NATIVE_PAGE_MARKER" in result.text
    assert "FINAL_NATIVE_PAGE_MARKER" in result.text
    assert result.text.index("NATIVE_PAGE_MARKER") < (
        result.text.index("FINAL_NATIVE_PAGE_MARKER")
    )
    assert result.pages_with_text == 2
    assert result.pages_without_text == (2,)


# Normalization integration tests


def test_processor_normalizes_txt_document(tmp_path: Path):
    path = tmp_path / "legal_document.txt"
    path.write_text(
        "  Section   302 IPC  \n\n\n  Judgment   ",
        encoding="utf-8",
    )

    result = process_document(path)

    assert result.text == "Section 302 IPC\n\nJudgment"
    assert result.filename == "legal_document.txt"
    assert result.extraction_method == "native"


def test_processor_preserves_hindi_and_mixed_text(tmp_path: Path):
    path = tmp_path / "hindi_document.txt"
    path.write_text(
        "  धारा   302 IPC  के अंतर्गत  ",
        encoding="utf-8",
    )

    result = process_document(path)

    assert result.text == "धारा 302 IPC के अंतर्गत"
    assert result.file_type == ".txt"
    assert result.ocr_confidence is None
