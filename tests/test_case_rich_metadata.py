import pytest
from datetime import date, datetime
from uuid import uuid4
from backend.schemas.case import CaseResponse

def test_case_response_supports_rich_legal_metadata():
    payload = {
        "id": uuid4(),
        "owner_id": uuid4(),
        "title": "State of Punjab v. Davinder Singh",
        "description": "Sub-classification of Scheduled Castes",
        "language": "en",
        "status": "ACTIVE",
        "security_level": "PRIVATE",
        "case_type": "Constitutional Appeal",
        "court_name": "Supreme Court of India",
        "case_number": "Civil Appeal No. 2317 of 2011",
        "parties": "State of Punjab vs Davinder Singh & Ors.",
        "facts": "Validity of Section 4(5) of Punjab Act 2006.",
        "legal_issues": "Whether sub-classification is permissible within SC reservation.",
        "filing_date": date(2011, 3, 15),
        "incident_date": None,
        "citation": "(2024) 8 SCC 1",
        "bench": "7-Judge Constitutional Bench",
        "judges": "Dr. D.Y. Chandrachud CJI, B.R. Gavai, Vikram Nath, Bela Trivedi, Pankaj Mithal, Manoj Misra, Satish Chandra Sharma JJ.",
        "judgment_date": date(2024, 8, 1),
        "legal_provisions": ["Article 14", "Article 16(4)", "Article 341"],
        "procedural_history": "Referred to 5-judge bench, then to 7-judge bench.",
        "outcome": "Sub-classification permissible; E.V. Chinnaiah overruled.",
        "has_judgment_document": True,
        "document_count": 3,
        "created_at": "2026-11-22T10:00:00Z",
        "updated_at": "2026-11-22T10:00:00Z",
    }
    case_resp = CaseResponse.model_validate(payload)
    assert case_resp.citation == "(2024) 8 SCC 1"
    assert case_resp.bench == "7-Judge Constitutional Bench"
    assert "Article 16(4)" in case_resp.legal_provisions
    assert case_resp.outcome.startswith("Sub-classification")
    assert case_resp.has_judgment_document is True

def test_serialize_case_populates_document_metadata():
    from backend.api.cases import serialize_case
    from backend.database.models.case import Case
    from backend.database.models.document import Document

    c = Case(
        id=uuid4(),
        owner_id=uuid4(),
        title="Test Case",
        status="ACTIVE",
        security_level="PRIVATE",
        citation="2024 INSC 100",
        bench="Division Bench",
        outcome="Allowed",
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    doc1 = Document(
        id=uuid4(),
        case_id=c.id,
        uploaded_by=c.owner_id,
        filename="Judgment.pdf",
        mime_type="application/pdf",
        file_size=100,
        storage_path="/tmp/j.pdf",
    )
    doc2 = Document(
        id=uuid4(),
        case_id=c.id,
        uploaded_by=c.owner_id,
        filename="Annexure.pdf",
        mime_type="application/pdf",
        file_size=100,
        storage_path="/tmp/a.pdf",
    )
    c.documents = [doc1, doc2]
    resp = serialize_case(c)
    assert resp.citation == "2024 INSC 100"
    assert resp.bench == "Division Bench"
    assert resp.outcome == "Allowed"
    assert resp.has_judgment_document is True
    assert resp.document_count == 2
