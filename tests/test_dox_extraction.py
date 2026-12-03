"""Tests for the extraction guarantees of the document intelligence agent.

The tests are split in two kinds and each one says which it is.

* The tests marked ``live`` use the optical character recognition engine
  and the PDF parser that are installed on this machine. They prove
  that a real scanned page can be read.
* The tests marked ``mocked`` replace the optical character recognition
  engine so that the handling of a failure can be checked on its own.
  A passing mocked test says nothing about the behaviour of the real
  engine.

No test in this file needs the database, the vector store, or the
language model.
"""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pymupdf
import pytesseract
import pytest
from PIL import Image, ImageDraw, ImageFont

from backend.agents.document_intelligence.agent import DocAgent
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.schemas import AgentInput
from backend.documents.processing_service import process_stored_document
from backend.document_intelligence.schemas import (
    DocExtractionRequest,
    Language,
    PageQuality,
    ProcessingStatus,
)
from backend.schemas.document import DocumentResponse


# Helpers


def _font(size: int) -> ImageFont.ImageFont:
    """Return a large font, so that the OCR engine can read the page."""

    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _write_pdf(path: Path, pages: list[str]) -> Path:
    with pymupdf.open() as document:
        for text in pages:
            page = document.new_page()
            if text:
                page.insert_text((72, 72), text)
        document.save(str(path))

    return path


def _write_scanned_pdf(path: Path, text: str) -> Path:
    """Write a PDF whose only page is a picture of the given text."""

    image_path = path.with_suffix(".png")

    _write_text_image(image_path, text)

    with pymupdf.open() as document:
        # The page is the size of the picture at the resolution the
        # extraction uses, so that the picture is not scaled down.
        page = document.new_page(width=612, height=144)
        page.insert_image(pymupdf.Rect(0, 0, 612, 144), filename=str(image_path))
        document.save(str(path))

    return path


def _write_text_image(path: Path, text: str) -> Path:
    """Write a picture of the given text, big enough to be read."""

    image = Image.new("RGB", (1700, 400), "white")
    ImageDraw.Draw(image).text(
        (40, 140),
        text,
        fill="black",
        font=_font(90),
    )
    image.save(path)

    return path


def _extract(path: Path, filename: str, **kwargs):
    request = DocExtractionRequest(
        document_id="doc-1",
        storage_path=str(path),
        filename=filename,
        **kwargs,
    )

    return DocAgent().extract(request)


def _mixed_pdf(path: Path) -> Path:
    """Write a PDF whose first page has text and whose second is a picture."""

    image_path = path.with_suffix(".scan.png")
    _write_text_image(image_path, "SCANNED PAGE MARKER")

    with pymupdf.open() as document:
        first = document.new_page()
        first.insert_text((72, 72), "NATIVE PAGE MARKER")

        second = document.new_page(width=612, height=144)
        second.insert_image(
            pymupdf.Rect(0, 0, 612, 144),
            filename=str(image_path),
        )

        document.save(str(path))

    return path


def _document_mock(path: Path):
    document = MagicMock()
    document.id = uuid4()
    document.case_id = uuid4()
    document.uploaded_by = uuid4()
    document.filename = path.name
    document.name = path.name
    document.type = "other"
    document.mime_type = "application/pdf"
    document.file_size = path.stat().st_size
    document.storage_path = str(path)
    document.language = None
    document.document_type = None
    document.verification_status = "unverified"
    document.full_text_status = "pending"
    document.content_hash = "0" * 64
    document.metadata = {}
    document.processing_metadata = {}
    document.status = "UPLOADED"

    return document


def _db_mock(document):
    db = MagicMock()
    db.scalar = AsyncMock(return_value=document)
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    db.execute = AsyncMock()
    db.flush = AsyncMock()
    db.rollback = AsyncMock()

    return db


# Live tests: the real PDF parser and the real OCR engine


def test_live_scanned_pdf_is_read_with_ocr(tmp_path: Path):
    """Live test: a picture of a page is read by the installed engine."""

    path = _write_scanned_pdf(
        tmp_path / "scanned.pdf",
        "HIGH COURT OF INDIA SCANNED PAGE",
    )

    result = _extract(path, "scanned.pdf")

    assert result.extraction_method == "ocr"
    assert result.pages[0].is_ocr is True
    assert result.pages[0].extraction_method == "ocr"
    assert result.ocr_confidence is not None
    assert "HIGH" in result.text.upper()
    assert result.errors == []


def test_live_mixed_pdf_reads_each_page_with_its_own_method(tmp_path: Path):
    """Live test: the page with text is not read again by the OCR engine."""

    path = _mixed_pdf(tmp_path / "mixed.pdf")

    result = _extract(path, "mixed.pdf")

    assert result.extraction_method == "hybrid"
    assert result.pages[0].extraction_method == "native"
    assert result.pages[0].is_ocr is False
    assert result.pages[1].extraction_method == "ocr"
    assert result.pages[1].is_ocr is True
    # The native page was not read a second time, so the confidence
    # comes from the page that was read with the OCR engine.
    assert result.ocr_confidence is not None


# The handling of a failure of the OCR engine.
# The engine is mocked in every test in this part.


def _break_ocr(monkeypatch, error: Exception):
    """Make the OCR engine fail with the given error."""

    from backend.documents import processor as processor_module

    def raise_error(image, language, source):
        raise error

    monkeypatch.setattr(
        processor_module,
        "extract_image_object",
        raise_error,
    )


def test_mocked_ocr_failure_leaves_the_document_partial(
    tmp_path: Path,
    monkeypatch,
):
    """Mocked test: one unreadable page does not lose the other pages."""

    _break_ocr(monkeypatch, RuntimeError("the engine is broken"))

    path = _mixed_pdf(tmp_path / "mixed.pdf")

    result = _extract(path, "mixed.pdf")

    # The page that failed is reported, not dropped.
    assert result.page_count == 2
    assert len(result.pages) == 2
    assert result.pages[1].quality_status == PageQuality.FAILED
    assert result.pages[1].errors == ["ocr_failed"]

    # The page that could be read is still there.
    assert "NATIVE PAGE MARKER" in result.pages[0].text
    assert result.pages[0].quality_status == PageQuality.GOOD

    # The document was read in part, and is not reported as complete.
    assert result.status == ProcessingStatus.PARTIAL
    assert result.needs_review is True
    assert any("Page 2" in error for error in result.errors)


def test_mocked_ocr_timeout_is_reported_as_a_timeout(
    tmp_path: Path,
    monkeypatch,
):
    """Mocked test: a timeout has its own category."""

    _break_ocr(monkeypatch, TimeoutError("the engine did not answer"))

    path = _mixed_pdf(tmp_path / "mixed.pdf")

    result = _extract(path, "mixed.pdf")

    assert result.pages[1].errors == ["ocr_timeout"]
    assert result.status == ProcessingStatus.PARTIAL


def test_mocked_missing_language_pack_is_reported_as_such(
    tmp_path: Path,
    monkeypatch,
):
    """Mocked test: a missing language pack is not the same as a break."""

    _break_ocr(
        monkeypatch,
        pytesseract.TesseractError(1, "failed loading language 'hin'"),
    )

    path = _mixed_pdf(tmp_path / "mixed.pdf")

    result = _extract(path, "mixed.pdf")

    assert result.pages[1].errors == ["ocr_language_pack_missing"]
    assert result.status == ProcessingStatus.PARTIAL


def test_mocked_absent_engine_is_reported_as_unavailable(
    tmp_path: Path,
    monkeypatch,
):
    """Mocked test: an engine that is not installed has its own category."""

    _break_ocr(monkeypatch, pytesseract.TesseractNotFoundError())

    path = _mixed_pdf(tmp_path / "mixed.pdf")

    result = _extract(path, "mixed.pdf")

    assert result.pages[1].errors == ["ocr_unavailable"]
    assert result.status == ProcessingStatus.PARTIAL


def test_mocked_ocr_failure_never_names_the_path_of_the_file(
    tmp_path: Path,
    monkeypatch,
):
    """Mocked test: the report does not leak a path of the server."""

    _break_ocr(
        monkeypatch,
        RuntimeError("cannot read the file"),
    )

    path = _mixed_pdf(tmp_path / "mixed.pdf")

    result = _extract(path, "mixed.pdf")

    for error in result.errors:
        assert str(tmp_path) not in error
        assert "cannot read" not in error


# Normalization


def test_normalization_keeps_the_legal_references(tmp_path: Path):
    """The names, dates, and numbers of a judgment survive the reading."""

    text = (
        "श्री राजेश कुमार वादी बनाम सत्या प्रकाश अस्पताल वाले वादी।\n"
        "Case No. Cr.M.P. 123/2024\n"
        "Section 302 IPC read with Section 228 of the Bharatiya Nyaya Sanhita.\n"
        "Judgment dated 12.03.2024 in the matter of Ramesh v. State of Bihar."
    )

    path = tmp_path / "judgment.txt"
    path.write_text(text, encoding="utf-8")

    result = _extract(path, "judgment.txt")

    for fragment in (
        "राजेश कुमार",
        "सत्या प्रकाश अस्पताल",
        "Cr.M.P. 123/2024",
        "Section 302 IPC",
        "Section 228",
        "Bharatiya Nyaya Sanhita",
        "12.03.2024",
        "Ramesh v. State of Bihar",
    ):
        assert fragment in result.text


def test_normalization_keeps_the_letters_and_the_source_text(
    tmp_path: Path,
):
    """The text as it was found is kept beside the normalized text."""

    # A letter that Unicode writes in two forms. The canonical form
    # that the normalization writes is the one Unicode says is the
    # composed one, except for the letters whose composed form Unicode
    # excludes.
    composed = "क़"
    decomposed = "क़"

    path = tmp_path / "judgment.txt"
    path.write_text(
        f"{decomposed} चेतना",
        encoding="utf-8",
    )

    result = _extract(path, "judgment.txt")

    # The text as it was found is kept, whatever the form it is in.
    assert decomposed in result.raw_text

    # The letter survived the normalization. It is written in the form
    # Unicode asks for, and no letter was dropped.
    assert composed in result.text or decomposed in result.text
    assert result.text.replace(" ", "") == result.raw_text.replace(" ", "")

    # The normalization does not change the text a second time.
    again = tmp_path / "again.txt"
    again.write_text(result.text, encoding="utf-8")

    assert _extract(again, "again.txt").text == result.text


def test_normalization_normalizes_the_lines_and_the_spacing(
    tmp_path: Path,
):
    """The reading of the file is tidied without losing the content."""

    newline = chr(10)
    carriage_return = chr(13)
    tab = chr(9)

    path = tmp_path / "judgment.txt"
    path.write_bytes(
        (
            "पहला   पैराग्राफ"
            + carriage_return
            + newline
            + carriage_return
            + newline
            + carriage_return
            + newline
            + "दूसरा पैराग्राय"
            + tab
            + tab
            + "मे"
        ).encode("utf-8")
    )

    result = _extract(path, "judgment.txt")

    assert carriage_return not in result.text
    assert "  " not in result.text
    assert tab not in result.text
    assert "पहला पैराग्राफ" in result.text
    assert "दूसरा पैराग्राय मे" in result.text

    # The paragraph break is kept, the empty lines are not kept.
    assert result.text.count(newline) == 2


def test_normalization_does_not_change_the_meaning_of_a_number(
    tmp_path: Path,
):
    """A number is not rounded, a date is not moved."""

    text = "Amount Rs. 1,00,000.50 on 01.01.2020 under Section 9"

    path = tmp_path / "order.txt"
    path.write_text(text, encoding="utf-8")

    result = _extract(path, "order.txt")

    assert "Rs. 1,00,000.50" in result.text
    assert "01.01.2020" in result.text
    assert "Section 9" in result.text


# The order of the pages and the provenance


def test_the_pages_keep_their_order_and_their_number(tmp_path: Path):
    path = _write_pdf(
        tmp_path / "judgment.pdf",
        ["FIRST PAGE MARKER", "SECOND PAGE MARKER", "THIRD PAGE MARKER"],
    )

    result = _extract(path, "judgment.pdf")

    assert [page.page_number for page in result.pages] == [1, 2, 3]
    assert "FIRST PAGE MARKER" in result.pages[0].text
    assert "SECOND PAGE MARKER" in result.pages[1].text
    assert "THIRD PAGE MARKER" in result.pages[2].text

    # The order of the pages is the order of the text of the document.
    assert result.text.index("FIRST") < result.text.index("SECOND")
    assert result.text.index("SECOND") < result.text.index("THIRD")


def test_the_result_never_carries_the_path_of_the_stored_file(
    tmp_path: Path,
):
    """The result of a reading does not expose where the file is kept."""

    path = _write_pdf(tmp_path / "judgment.pdf", ["A DOCUMENT"])

    result = _extract(path, "judgment.pdf")

    assert str(tmp_path) not in str(result.metadata)
    assert str(tmp_path) not in str(result.warnings)
    assert str(tmp_path) not in str(result.errors)


# The request and the authorization


async def test_a_document_without_a_path_is_refused():
    """A reference without a path to the file carries no provenance."""

    agent_input = AgentInput(
        request_id="request-1",
        workflow_id="workflow-1",
        case_id="case-1",
        authorized_context={
            "documents": [
                {
                    "document_id": "doc-1",
                    "filename": "judgment.pdf",
                }
            ]
        },
    )

    context = AgentContext(
        user_id="user-1",
        case_id="case-1",
        authorized_document_ids={"doc-1"},
    )

    result = await DocAgent().execute(agent_input, "trace-1", context)

    assert result.status == AgentStatus.FAILED
    assert result.errors


async def test_a_document_outside_the_authorized_scope_is_refused(
    tmp_path: Path,
):
    """The agent does not read a document it was not given."""

    path = _write_pdf(tmp_path / "judgment.pdf", ["CONFIDENTIAL"])

    agent_input = AgentInput(
        request_id="request-1",
        workflow_id="workflow-1",
        case_id="case-1",
        document_ids=["doc-1"],
        authorized_context={
            "documents": [
                {
                    "document_id": "doc-1",
                    "storage_path": str(path),
                    "filename": "judgment.pdf",
                }
            ]
        },
    )

    context = AgentContext(
        user_id="user-1",
        case_id="case-1",
        authorized_document_ids=set(),
    )

    result = await DocAgent().execute(agent_input, "trace-1", context)

    assert result.status == AgentStatus.FAILED
    assert result.evidence == []
    assert "CONFIDENTIAL" not in str(result.structured_data)


# The workflow


async def test_a_missing_stored_file_marks_the_document_as_failed(
    tmp_path: Path,
):
    """The file of a document that is gone is reported, not ignored."""

    path = tmp_path / "judgment.pdf"
    path.write_bytes(b"%PDF-1.4 something")

    document = _document_mock(path)
    db = _db_mock(document)

    path.unlink()

    with pytest.raises(FileNotFoundError):
        await process_stored_document(document.id, db)

    assert document.status == "FAILED"


async def test_a_database_failure_marks_the_document_as_failed(
    tmp_path: Path,
    monkeypatch,
):
    """A failure of the database is reported and is not swallowed."""

    monkeypatch.setattr("backend.documents.storage.STORAGE_DIR", tmp_path)
    path = _write_pdf(tmp_path / "judgment.pdf", ["A DOCUMENT"])

    document = _document_mock(path)
    db = _db_mock(document)
    # A failure while persisting the chunk list, which is inside the
    # protected transaction, leaves the document as failed.
    db.flush = AsyncMock(side_effect=RuntimeError("the database is down"))

    with pytest.raises(RuntimeError):
        await process_stored_document(document.id, db)

    assert document.status == "FAILED"


async def test_a_partly_read_document_is_held_for_a_person(
    tmp_path: Path,
    monkeypatch,
):
    """A document that was read in part is not reported as processed."""

    monkeypatch.setattr("backend.documents.storage.STORAGE_DIR", tmp_path)
    from backend.documents import processor as processor_module

    def raise_error(image, language, source):
        raise RuntimeError("the engine is broken")

    original = processor_module.extract_image_object
    processor_module.extract_image_object = raise_error

    try:
        path = _mixed_pdf(tmp_path / "mixed.pdf")

        document = _document_mock(path)
        db = _db_mock(document)

        await process_stored_document(document.id, db)
    finally:
        processor_module.extract_image_object = original

    # The status is one the interface already knew, and the document is
    # held for a person rather than reported as processed.
    assert document.status == "REVIEW_REQUIRED"


async def test_the_answer_of_the_endpoint_keeps_its_shape(
    tmp_path: Path,
    monkeypatch,
):
    """The response of the process endpoint keeps its fields."""

    monkeypatch.setattr("backend.documents.storage.STORAGE_DIR", tmp_path)
    path = _write_pdf(tmp_path / "judgment.pdf", ["A DOCUMENT"])

    document = _document_mock(path)
    db = _db_mock(document)

    processed = await process_stored_document(document.id, db)

    response = DocumentResponse.model_validate(processed)

    assert response.status == "PROCESSED"
    assert response.language == "en"
    assert response.filename == "judgment.pdf"
    assert response.mime_type == "application/pdf"
