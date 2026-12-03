"""Tests for the improved eCourts → Knowledge Graph builder.

Tests relationship extraction, entity normalization, and full-text
support. These do not require Neo4j or eCourts connectivity.
"""

from __future__ import annotations

from backend.ecourts.schemas import CaseRecord
from backend.web_research.ecourts_kg_builder import (
    _build_text_for_case,
    _chunk_id,
    _document_id,
    _entity_id,
    _extract_entities_from_case,
    _extract_relationships_from_case,
    _normalize_person_name,
)


def test_normalize_person_name_strips_titles():
    assert _normalize_person_name("Mr. John Doe") == "John Doe"
    assert _normalize_person_name("Dr. A. B. Smith") == "A. B. Smith"
    assert _normalize_person_name("Adv. Alice") == "Alice"
    assert _normalize_person_name("Justice Kumar") == "Kumar"
    assert _normalize_person_name("Shri Ram") == "Ram"
    assert _normalize_person_name("Smt. Seeta") == "Seeta"
    assert _normalize_person_name("Late. Mohan") == "Mohan"


def test_entity_id_is_deterministic():
    a = _entity_id("court", "Supreme Court of India")
    b = _entity_id("court", "Supreme Court of India")
    assert a == b
    assert a.startswith("court:")


def test_document_id_from_case_record():
    record = CaseRecord(cnr="CNR123", id="case-1")
    assert _document_id(record) == "ecourts:CNR123"


def test_document_id_fallback():
    record = CaseRecord()
    doc_id = _document_id(record)
    assert doc_id.startswith("ecourts:")


def test_chunk_id_is_deterministic():
    a = _chunk_id("doc:1", "metadata")
    b = _chunk_id("doc:1", "metadata")
    assert a == b
    assert a.startswith("chunk:")


def test_extract_entities_normalizes_person_names():
    record = CaseRecord(
        cnr="CNR123",
        petitioners=["Mr. John Doe", "Dr. A. B. Smith"],
        respondents=["Ms. Jane Smith"],
    )
    entities = _extract_entities_from_case(record)
    person_entities = [e for e in entities if e["entity_type"] == "PERSON"]
    # Same person appearing in different roles should map to same ID.
    person_ids = {e["entity_id"] for e in person_entities}
    assert len(person_ids) == 3  # three distinct people


def test_extract_relationships_structured():
    record = CaseRecord(
        cnr="CNR456",
        court_name="Delhi High Court",
        court_code="DHC001",
        petitioners=["Ram Kumar"],
        respondents=["Shyam Lal"],
        petitioner_advocates=["Adv. Alice"],
        respondent_advocates=["Adv. Bob"],
        judges=["Justice Singh"],
        acts_and_sections=["Indian Penal Code Section 420"],
        case_status="pending",
    )

    relationships = _extract_relationships_from_case(record)
    types = {r["relationship_type"] for r in relationships}

    assert "HEARD_BY" in types
    assert "FILED_BY" in types
    assert "AGAINST" in types
    assert "REPRESENTED_BY" in types
    assert "ADVOCATES_FOR" in types
    assert "GOVERNED_BY" in types
    assert "INVOKES" in types
    assert "HEARD_AT" in types

    # Verify all relationship types are from the allowlist.
    allowed = {
        "HEARD_BY", "FILED_BY", "AGAINST", "REPRESENTED_BY",
        "ADVOCATES_FOR", "GOVERNED_BY", "INVOKES", "HEARD_AT",
    }
    assert all(r["relationship_type"] in allowed for r in relationships)


def test_extract_relationships_has_source_target():
    record = CaseRecord(
        cnr="CNR456",
        petitioners=["Ram Kumar"],
        judges=["Justice Singh"],
    )
    relationships = _extract_relationships_from_case(record)
    for rel in relationships:
        assert "source_entity_id" in rel
        assert "target_entity_id" in rel
        assert "relationship_type" in rel
        assert "properties" in rel


def test_extract_relationships_empty_case():
    record = CaseRecord()
    relationships = _extract_relationships_from_case(record)
    assert relationships == []


def test_build_text_includes_full_text_flags():
    record = CaseRecord(
        cnr="CNR999",
        has_judgments=True,
        has_orders=True,
        order_count=5,
        judgment_count=3,
        hearing_count=10,
    )
    text = _build_text_for_case(record)
    assert "Judgment text available: yes" in text
    assert "Order text available: yes" in text
    assert "Orders: 5" in text
    assert "Judgments: 3" in text
    assert "Hearings: 10" in text


def test_extract_entities_acts_and_sections_split():
    record = CaseRecord(
        acts_and_sections=[
            "Indian Penal Code Section 420",
            "Code of Criminal Procedure Section 156",
            "Just some act name",
        ]
    )
    entities = _extract_entities_from_case(record)
    laws = {e["name"] for e in entities if e["entity_type"] == "LAW"}
    sections = {e["name"] for e in entities if e["entity_type"] == "SECTION"}

    assert "Indian Penal Code" in laws
    assert "Code of Criminal Procedure" in laws
    assert "Just some act name" in laws
    assert "Section 420" in sections
    assert "Section 156" in sections
