
from pathlib import Path

import pytest
from docx import Document

from backend.documents.document_text_extractor import (
    extract_docx_text,
    extract_txt_text,
)


def test_extract_docx_paragraphs(tmp_path: Path):
    path = tmp_path / "legal_document.docx"

    document = Document()
    document.add_paragraph("IN THE HIGH COURT OF MADHYA PRADESH")
    document.add_paragraph("Case Number: TEST-2026")
    document.save(str(path))

    text = extract_docx_text(path)

    assert "HIGH COURT OF MADHYA PRADESH" in text
    assert "TEST-2026" in text


def test_extract_docx_table(tmp_path: Path):
    path = tmp_path / "legal_table.docx"

    document = Document()
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Case Number"
    table.cell(0, 1).text = "TEST-2026"
    document.save(str(path))

    text = extract_docx_text(path)

    assert "Case Number" in text
    assert "TEST-2026" in text


def test_extract_txt(tmp_path: Path):
    path = tmp_path / "legal_document.txt"
    path.write_text(
        "Legal document text\nHindi text: न्यायालय",
        encoding="utf-8",
    )

    text = extract_txt_text(path)

    assert "Legal document text" in text
    assert "न्यायालय" in text


def test_txt_with_utf8_bom(tmp_path: Path):
    path = tmp_path / "bom_document.txt"
    path.write_text("\ufeffLegal text", encoding="utf-8")

    assert extract_txt_text(path) == "Legal text"


def test_missing_docx_raises_error(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        extract_docx_text(tmp_path / "missing.docx")


def test_missing_txt_raises_error(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        extract_txt_text(tmp_path / "missing.txt")


def test_wrong_docx_extension_raises_error(tmp_path: Path):
    path = tmp_path / "document.txt"
    path.write_text("sample", encoding="utf-8")

    with pytest.raises(ValueError, match="Only DOCX files are supported"):
        extract_docx_text(path)


def test_wrong_txt_extension_raises_error(tmp_path: Path):
    path = tmp_path / "document.docx"
    path.write_text("sample", encoding="utf-8")

    with pytest.raises(ValueError, match="Only TXT files are supported"):
        extract_txt_text(path)
