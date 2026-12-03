"""Tests for Doc, the document intelligence agent.

The tests that need an optical character recognition engine use the
Tesseract installation of this machine. The tests that only check how
the agent reacts to a failure mock the engine and are marked as such.
"""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pymupdf
import pytest
from docx import Document as DocxDocument
from PIL import Image, ImageDraw

from backend.agents.document_intelligence.agent import DocAgent
from backend.agents.context import AgentContext
from backend.agents.enums import AgentStatus
from backend.agents.schemas import AgentInput
from backend.documents.processing_service import process_stored_document
from backend.document_intelligence.schemas import (
    DocExtractionRequest,
    DocumentType,
    Language,
    ProcessingStatus,
)
from backend.document_intelligence.service import DocumentIntelligenceService
from backend.ml.classification.src.schemas import ClassificationResult
from backend.ml.ner.src.schemas import EntitySpan, NERResult


def _request(
    path: Path,
    filename: str,
    *,
    document_id: str = "doc-1",
    mime_type: str | None = None,
) -> DocExtractionRequest:
    return DocExtractionRequest(
        document_id=document_id,
        storage_path=str(path),
        filename=filename,
        mime_type=mime_type,
    )


def _extract(path: Path, filename: str, **kwargs):
    return DocAgent().extract(_request(path, filename, **kwargs))


def _write_pdf(path: Path, pages: list[str]) -> Path:
    with pymupdf.open() as document:
        for text in pages:
            page = document.new_page()
            if text:
                page.insert_text((72, 72), text)
        document.save(str(path))

    return path


# Valid documents


def test_agent_reads_a_native_pdf(tmp_path: Path):
    path = _write_pdf(
        tmp_path / "judgment.pdf",
        ["HIGH COURT OF INDIA TEST-2026"],
    )

    result = _extract(path, "judgment.pdf")

    assert result.status == ProcessingStatus.COMPLETED
    assert "TEST-2026" in result.text
    assert result.language == Language.ENGLISH
    assert result.extraction_method == "native"
    assert result.page_count == 1
    assert result.ocr_confidence is None
    assert result.needs_review is False
    assert result.errors == []


def test_agent_keeps_the_page_boundaries_of_a_pdf(tmp_path: Path):
    path = _write_pdf(
        tmp_path / "judgment.pdf",
        ["FIRST PAGE MARKER", "SECOND PAGE MARKER"],
    )

    result = _extract(path, "judgment.pdf")

    assert result.page_count == 2
    assert [page.page_number for page in result.pages] == [1, 2]
    assert "FIRST PAGE MARKER" in result.pages[0].text
    assert "SECOND PAGE MARKER" in result.pages[1].text


def test_agent_reads_a_hindi_document(tmp_path: Path):
    path = tmp_path / "petition.txt"
    path.write_text(
        "धारा 302 IPC के अंतर्गत दण्ड का प्रावधान यहाँ लिखा गया है।",
        encoding="utf-8",
    )

    result = _extract(path, "petition.txt")

    assert result.language == Language.HINDI
    assert "धारा 302" in result.text


def test_agent_reads_a_mixed_language_document(tmp_path: Path):
    path = tmp_path / "mixed.txt"
    path.write_text(
        "Section 302 IPC धारा 302 के अंतर्गत दण्ड का प्रावधान",
        encoding="utf-8",
    )

    result = _extract(path, "mixed.txt")

    assert result.language == Language.MIXED
    assert "Section 302 IPC" in result.text
    assert "धारा 302" in result.text


def test_agent_reads_a_docx_document(tmp_path: Path):
    path = tmp_path / "judgment.docx"
    document = DocxDocument()
    document.add_paragraph("High Court TEST-2026")
    document.save(str(path))

    result = _extract(path, "judgment.docx")

    assert "TEST-2026" in result.text
    assert result.extraction_method == "native"
    assert result.pages == []


# Optical character recognition


def test_agent_reads_an_image_with_ocr(tmp_path: Path):
    path = tmp_path / "scan.png"
    image = Image.new("RGB", (1200, 200), "white")
    ImageDraw.Draw(image).text(
        (30, 50),
        "HIGH COURT CASE TEST 2026",
        fill="black",
    )
    image.save(path)

    result = _extract(path, "scan.png")

    assert result.extraction_method == "ocr"
    assert "HIGH" in result.text.upper()
    assert result.ocr_confidence is not None
    assert 0 <= result.ocr_confidence <= 100
    assert result.pages[0].is_ocr is True


def test_agent_falls_back_to_ocr_for_a_page_without_text(
    tmp_path: Path,
    monkeypatch,
):
    """The OCR engine is mocked so the fallback is checked on its own."""

    from backend.documents import processor as processor_module
    from backend.documents.ocr_engine import OCRResult

    def fake_extract_image_object(image, language, source):
        return OCRResult(
            text="OCR PAGE MARKER",
            confidence=91.0,
            word_count=3,
            language=language,
            source=source,
        )

    monkeypatch.setattr(
        processor_module,
        "extract_image_object",
        fake_extract_image_object,
    )

    path = tmp_path / "mixed.pdf"
    with pymupdf.open() as document:
        first = document.new_page()
        first.insert_text((72, 72), "NATIVE PAGE MARKER")
        document.new_page()
        document.save(str(path))

    result = _extract(path, "mixed.pdf")

    assert result.extraction_method == "hybrid"
    assert result.pages[0].is_ocr is False
    assert result.pages[1].is_ocr is True
    assert "OCR PAGE MARKER" in result.pages[1].text
    assert result.ocr_confidence == 91.0
    assert result.page_count == 2


# Invalid documents


def test_agent_refuses_an_unsupported_document_type(tmp_path: Path):
    path = tmp_path / "program.exe"
    path.write_bytes(b"MZ\x90\x00")

    with pytest.raises(ValueError, match="not supported"):
        _extract(path, "program.exe")


def test_agent_refuses_a_document_that_does_not_match_its_extension(
    tmp_path: Path,
):
    path = tmp_path / "fake.pdf"
    path.write_bytes(b"this is not a pdf at all")

    with pytest.raises(ValueError, match="does not match"):
        _extract(path, "fake.pdf")


def test_agent_refuses_an_empty_document(tmp_path: Path):
    path = tmp_path / "empty.txt"
    path.write_bytes(b"")

    with pytest.raises(ValueError, match="empty"):
        _extract(path, "empty.txt")


def test_agent_refuses_a_missing_document(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        _extract(tmp_path / "missing.pdf", "missing.pdf")


def test_agent_refuses_a_document_that_is_too_large(tmp_path: Path, monkeypatch):
    settings = MagicMock()
    settings.max_upload_size_mb = 0

    monkeypatch.setattr(
        "backend.documents.validator.get_settings",
        lambda: settings,
    )

    path = tmp_path / "judgment.pdf"
    path.write_bytes(b"%PDF-1.4 something")

    with pytest.raises(ValueError, match="exceeds"):
        _extract(path, "judgment.pdf")


def test_agent_refuses_a_document_whose_type_does_not_match_its_mime(
    tmp_path: Path,
):
    path = tmp_path / "judgment.pdf"
    path.write_bytes(b"%PDF-1.4 something")

    with pytest.raises(ValueError, match="does not match"):
        _extract(path, "judgment.pdf", mime_type="text/plain")


# The agent contract


async def test_agent_fails_when_no_document_is_supplied():
    agent_input = AgentInput(
        request_id="request-1",
        workflow_id="workflow-1",
        case_id="case-1",
    )

    context = AgentContext(user_id="user-1", case_id="case-1")

    result = await DocAgent().execute(agent_input, "trace-1", context)

    assert result.status == AgentStatus.FAILED
    assert result.errors
    assert result.structured_data.get("documents") is None
    assert result.evidence == []


async def test_agent_refuses_a_document_outside_the_authorized_scope(
    tmp_path: Path,
):
    path = _write_pdf(tmp_path / "judgment.pdf", ["SECRET DOCUMENT"])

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
        authorized_document_ids={"another-document"},
    )

    result = await DocAgent().execute(agent_input, "trace-1", context)

    assert result.status == AgentStatus.FAILED
    assert "authorized" in result.errors[0]
    assert result.evidence == []


async def test_agent_reads_an_authorized_document(tmp_path: Path):
    path = _write_pdf(tmp_path / "judgment.pdf", ["AUTHORIZED DOCUMENT"])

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
        authorized_document_ids={"doc-1"},
    )

    result = await DocAgent().execute(agent_input, "trace-1", context)

    assert result.status == AgentStatus.SUCCESS
    assert result.errors == []
    assert result.evidence[0].document_id == "doc-1"
    assert result.evidence[0].page_number == 1
    assert "AUTHORIZED DOCUMENT" in result.evidence[0].passage_text

    document = result.structured_data["documents"][0]
    assert document["document_id"] == "doc-1"
    assert document["language"] == "en"
    assert document["page_count"] == 1


async def test_agent_does_not_report_a_document_it_could_not_read(
    tmp_path: Path,
):
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.7 broken")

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
                    "filename": "broken.pdf",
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
    assert result.evidence == []
    assert result.structured_data["documents"] == []


# The handover to the entity and the classification agent


class _StubClassifier:
    def classify(self, request):
        return ClassificationResult(
            label="judgment",
            confidence=0.92,
            model_version="stub-1",
        )


class _StubEntityService:
    def extract_entities(self, request):
        return NERResult(
            entities=(
                EntitySpan(
                    text="High Court",
                    label="COURT",
                    start=0,
                    end=10,
                ),
            ),
            model_version="stub-1",
        )


def test_handover_carries_the_answer_of_the_other_agents(tmp_path: Path):
    path = tmp_path / "judgment.txt"
    path.write_text("High Court judgment", encoding="utf-8")

    result = _extract(path, "judgment.txt")

    handoff = DocumentIntelligenceService().handoff(
        result,
        entity_service=_StubEntityService(),
        classification_service=_StubClassifier(),
    )

    assert handoff.document_label == "judgment"
    assert handoff.document_type == DocumentType.JUDGMENT
    assert handoff.classification_confidence == 0.92
    assert handoff.entities[0].label == "COURT"
    assert handoff.warnings == []


def test_handover_reports_a_missing_agent_without_inventing_an_answer(
    tmp_path: Path,
):
    path = tmp_path / "judgment.txt"
    path.write_text("High Court judgment", encoding="utf-8")

    result = _extract(path, "judgment.txt")

    handoff = DocumentIntelligenceService().handoff(result)

    assert handoff.document_label is None
    assert handoff.entities == []
    assert "No classification agent is available." in handoff.warnings
    assert "No entity agent is available." in handoff.warnings


def test_handover_reports_a_failing_agent_without_inventing_an_answer(
    tmp_path: Path,
):
    class _FailingClassifier:
        def classify(self, request):
            raise RuntimeError("The provider is not reachable.")

    path = tmp_path / "judgment.txt"
    path.write_text("High Court judgment", encoding="utf-8")

    result = _extract(path, "judgment.txt")

    handoff = DocumentIntelligenceService().handoff(
        result,
        classification_service=_FailingClassifier(),
    )

    assert handoff.document_label is None
    assert handoff.classification_confidence is None
    assert "The document could not be classified." in handoff.warnings


# The processing workflow


def _document_mock(path: Path):
    document = MagicMock()
    document.id = uuid4()
    document.case_id = uuid4()
    document.filename = path.name
    document.mime_type = "application/pdf"
    document.file_size = path.stat().st_size
    document.storage_path = str(path)
    document.language = None
    document.document_type = None
    document.status = "UPLOADED"

    return document


async def test_processing_keeps_the_page_of_every_chunk(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("backend.documents.storage.STORAGE_DIR", tmp_path)
    path = _write_pdf(
        tmp_path / "judgment.pdf",
        ["FIRST PAGE MARKER", "SECOND PAGE MARKER"],
    )

    document = _document_mock(path)

    db = MagicMock()
    db.scalar = AsyncMock(return_value=document)
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    db.execute = AsyncMock()
    db.flush = AsyncMock()
    db.rollback = AsyncMock()

    processed = await process_stored_document(document.id, db)

    assert processed.status == "PROCESSED"
    assert processed.language == "en"

    chunks = db.add_all.call_args[0][0]
    assert [chunk.page_number for chunk in chunks] == [1, 2]
    assert chunks[0].text == "FIRST PAGE MARKER"
    assert chunks[1].text == "SECOND PAGE MARKER"


async def test_processing_marks_a_document_that_could_not_be_read_as_failed(
    tmp_path: Path,
    monkeypatch,
):
    monkeypatch.setattr("backend.documents.storage.STORAGE_DIR", tmp_path)
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.7 broken")

    document = _document_mock(path)

    db = MagicMock()
    db.scalar = AsyncMock(return_value=document)
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    db.execute = AsyncMock()
    db.flush = AsyncMock()
    db.rollback = AsyncMock()
    db.rollback = AsyncMock()

    with pytest.raises(Exception):
        await process_stored_document(document.id, db)

    assert document.status == "FAILED"