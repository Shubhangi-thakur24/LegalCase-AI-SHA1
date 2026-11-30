"""Tests for the eCourts → Knowledge Graph builder logic.

These tests do not require Neo4j or eCourts connectivity — they validate
entity extraction, ID generation, and text building from normalized case
records.
"""

from __future__ import annotations

from backend.ecourts.schemas import CaseRecord
from backend.web_research.ecourts_kg_builder import (
    _build_text_for_case,
    _chunk_id,
    _document_id,
    _entity_id,
    _extract_entities_from_case,
)


def test_entity_id_is_deterministic():
    a = _entity_id("court", "Supreme Court of India")
    b = _entity_id("court", "Supreme Court of India")
    assert a == b
    assert a.startswith("court:")


def test_document_id_from_case_record():
    record = CaseRecord(cnr="CNR123", id="case-1")
    assert _document_id(record) == "ecourts:CNR123"


def test_document_id_fallback():
    record = CaseRecord()  # no identifiers
    doc_id = _document_id(record)
    assert doc_id.startswith("ecourts:")


def test_chunk_id_is_deterministic():
    a = _chunk_id("doc:1", "metadata")
    b = _chunk_id("doc:1", "metadata")
    assert a == b
    assert a.startswith("chunk:")


def test_extract_entities_from_case_full():
    record = CaseRecord(
        cnr="CNR123",
        court_name="Supreme Court of India",
        court_code="SC001",
        petitioners=["John Doe", "Acme Corp"],
        respondents=["Jane Smith"],
        petitioner_advocates=["Adv. Alice"],
        respondent_advocates=["Adv. Bob"],
        judges=["Justice Kumar"],
        acts_and_sections=["Indian Penal Code Section 420", "Section 377"],
        case_status="pending",
    )

    entities = _extract_entities_from_case(record)
    names = {e["name"] for e in entities}
    types = {e["entity_type"] for e in entities}

    assert "Supreme Court of India" in names
    assert "Court SC001" in names
    assert "CNR123" in names
    assert "John Doe" in names
    assert "Jane Smith" in names
    assert "Adv. Alice" in names
    assert "Adv. Bob" in names
    assert "Justice Kumar" in names
    assert "Indian Penal Code" in names

    assert "COURT" in types
    assert "CASE" in types
    assert "PERSON" in types
    assert "LAW" in types


def test_extract_entities_empty_case():
    record = CaseRecord()
    entities = _extract_entities_from_case(record)
    assert entities == []


def test_build_text_for_case():
    record = CaseRecord(
        cnr="CNR999",
        court_name="Delhi High Court",
        case_type="Civil",
        case_status="pending",
        petitioners=["Ram"],
        respondents=["Shyam"],
        acts_and_sections=["Indian Penal Code Section 420"],
    )

    text = _build_text_for_case(record)
    assert "Case: CNR999" in text
    assert "Court: Delhi High Court" in text
    assert "Case type: Civil" in text
    assert "Petitioners: Ram" in text
    assert "Respondents: Shyam" in text
    assert "Acts and sections: Indian Penal Code Section 420" in text


def test_build_text_for_case_minimal():
    record = CaseRecord()
    text = _build_text_for_case(record)
    assert "Case: " in text
    assert "Court: Not available" in text
