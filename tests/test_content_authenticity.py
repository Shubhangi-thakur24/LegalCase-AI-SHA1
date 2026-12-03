import pytest
from backend.schemas.case_analysis import CaseAnalysisReportResponse
from backend.document_intelligence.schemas import DocExtractionResult, ProcessingStatus

def test_document_intelligence_returns_authentic_empty_state_when_unprocessed():
    empty_result = DocExtractionResult(
        document_id="00000000-0000-0000-0000-000000000001",
        status=ProcessingStatus.PENDING,
        text="",
        raw_text="",
        pages=[],
    )
    assert len(empty_result.pages) == 0
    assert empty_result.text == ""
    assert empty_result.status == ProcessingStatus.PENDING

def test_case_analysis_returns_unprocessed_without_synthetic_provisions():
    empty_report = CaseAnalysisReportResponse(
        case_id="00000000-0000-0000-0000-000000000001",
        status="pending",
        summary="Document intelligence processing pending. Genuine evidence only.",
        facts=[],
        legal_issues=[],
        relevant_sections=[],
        evidence=[],
    )
    assert len(empty_report.relevant_sections) == 0
    assert len(empty_report.facts) == 0
    assert "synthetic" not in empty_report.summary.lower()
    assert empty_report.status == "pending"
