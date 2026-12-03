import pytest
from backend.services.case_chat import CaseChatService


def sample_records():
    return [
        {
            "chunk_id": "c1",
            "document_id": "d1",
            "source_ref": "S1",
            "filename": "FIR_Record.pdf",
            "text": "The accused was booked under Section 103 BNS following an altercation at the site.",
        },
        {
            "chunk_id": "c2",
            "document_id": "d1",
            "source_ref": "S2",
            "filename": "Witness_Statement.pdf",
            "text": "Witness Ramesh deposed that he saw the accused leaving at 10 PM.",
        },
    ]


def test_statutory_offline_synthesis():
    query = "What are the ingredients of Section 103 BNS in this FIR?"
    answer = CaseChatService._synthesize_grounded_case_answer(
        query=query,
        results=sample_records(),
        language="en",
    )
    assert "Statutory Provision" in answer or "Statutory Framework" in answer
    assert "### Suggested Next Inquiries" in answer
    assert "[S1]" in answer or "S1" in answer


def test_evidentiary_offline_synthesis():
    query = "What did the witness state in the cross-examination timeline?"
    answer = CaseChatService._synthesize_grounded_case_answer(
        query=query,
        results=sample_records(),
        language="en",
    )
    assert "Evidentiary Record" in answer or "Witness" in answer
    assert "### Suggested Next Inquiries" in answer


def test_strategy_offline_synthesis():
    query = "What are the strongest grounds for regular bail under Section 483 BNSS?"
    answer = CaseChatService._synthesize_grounded_case_answer(
        query=query,
        results=sample_records(),
        language="en",
    )
    assert "Strategic Legal Assessment" in answer or "Grounds for Relief" in answer
    assert "### Suggested Next Inquiries" in answer


def test_hindi_offline_synthesis():
    query = "इस मामले में जमानत के मुख्य आधार क्या हैं?"
    answer = CaseChatService._synthesize_grounded_case_answer(
        query=query,
        results=sample_records(),
        language="hi",
    )
    assert "जमानत" in answer or "साक्ष्य" in answer
    assert "### Suggested Next Inquiries" in answer
