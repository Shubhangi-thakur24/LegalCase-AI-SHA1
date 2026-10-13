from pathlib import Path

import fitz
import pytest

from backend.documents.text_extractor import extract_pdf_text


def test_missing_pdf_raises_error(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        extract_pdf_text(tmp_path / "missing.pdf")


def test_non_pdf_path_raises_error(tmp_path: Path):
    text_file = tmp_path / "sample.txt"
    text_file.write_text("Sample legal text", encoding="utf-8")

    with pytest.raises(
        ValueError,
        match="Only PDF files are supported",
    ):
        extract_pdf_text(text_file)


def test_scanned_style_pdf_has_no_extractable_text(
    tmp_path: Path,
):
    pdf_path = tmp_path / "scanned_style.pdf"

    with fitz.open() as document:
        document.new_page()
        document.save(pdf_path)

    result = extract_pdf_text(pdf_path)

    assert result.page_count == 1
    assert result.pages_with_text == 0
    assert result.pages_without_text == (1,)
    assert result.text == ""
    assert result.page_texts == ("",)


def test_extracts_pdf_metadata(tmp_path: Path):
    pdf_path = tmp_path / "legal_document.pdf"

    with fitz.open() as document:
        page = document.new_page()
        page.insert_text((72, 72), "Sample judgment text")
        document.set_metadata(
            {
                "title": "Sample Judgment",
                "author": "High Court",
                "subject": "Civil Appeal",
            }
        )
        document.save(pdf_path)

    result = extract_pdf_text(pdf_path)

    assert result.metadata["title"] == "Sample Judgment"
    assert result.metadata["author"] == "High Court"
    assert result.metadata["subject"] == "Civil Appeal"
    assert result.pages_with_text == 1
    assert result.pages_without_text == ()
    assert result.page_texts == ("Sample judgment text",)


def test_metadata_fields_exist_when_pdf_metadata_is_empty(
    tmp_path: Path,
):
    pdf_path = tmp_path / "no_metadata.pdf"

    with fitz.open() as document:
        document.new_page()
        document.set_metadata({})
        document.save(pdf_path)

    result = extract_pdf_text(pdf_path)

    assert result.page_count == 1
    assert result.metadata["title"] is None
    assert result.metadata["author"] is None
    assert result.metadata["subject"] is None
    assert result.metadata["keywords"] is None
    assert result.metadata["creator"] is None
    assert result.metadata["producer"] is None
    assert result.metadata["creation_date"] is None
    assert result.metadata["modification_date"] is None
    assert result.metadata["format"] == "PDF 1.7"
    assert result.page_texts == ("",)


def test_extracts_text_from_multiple_pages(tmp_path: Path):
    pdf_path = tmp_path / "multi_page.pdf"

    with fitz.open() as document:
        first_page = document.new_page()
        first_page.insert_text((72, 72), "First page legal text")

        second_page = document.new_page()
        second_page.insert_text((72, 72), "Second page legal text")

        document.save(pdf_path)

    result = extract_pdf_text(pdf_path)

    assert result.page_count == 2
    assert result.pages_with_text == 2
    assert result.pages_without_text == ()
    assert len(result.page_texts) == 2
    assert "First page legal text" in result.page_texts[0]
    assert "Second page legal text" in result.page_texts[1]
    assert "First page legal text" in result.text
    assert "Second page legal text" in result.text

