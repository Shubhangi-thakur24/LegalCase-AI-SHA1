"""Tests for Indian Kanoon and IJFMR connectors.

Tests entity extraction, ID normalization, and relationship extraction
from unstructured text. No external connectivity required.
"""

from __future__ import annotations

from backend.web_research.connectors.base import SearchResult
from backend.web_research.web_research_kg_builder import (
    _build_text_chunk,
    _document_id,
    _entity_id,
    _extract_entities_from_text,
    _extract_relationships_from_text,
    _normalize_person_name,
)


def test_entity_id_is_deterministic():
    a = _entity_id("court", "Delhi High Court")
    b = _entity_id("court", "Delhi High Court")
    assert a == b
    assert a.startswith("court:")


def test_normalize_person_name_strips_titles():
    assert _normalize_person_name("Mr. John Doe") == "John Doe"
    assert _normalize_person_name("Dr. A. B. Smith") == "A. B. Smith"
    assert _normalize_person_name("Adv. Alice") == "Alice"
    assert _normalize_person_name("Justice Kumar") == "Kumar"
    assert _normalize_person_name("Shri Ram") == "Ram"


def test_document_id_is_deterministic():
    a = _document_id("indian_kanoon", "https://indiankanoon.org/doc/12345/")
    b = _document_id("indian_kanoon", "https://indiankanoon.org/doc/12345/")
    assert a == b
    assert a.startswith("web:indian_kanoon:")


def test_extract_entities_from_text_persons():
    text = (
        "Mr. John Doe appeared before Justice Kumar. "
        "Dr. A. B. Smith represented the petitioner."
    )
    entities = _extract_entities_from_text(text, "https://example.com/doc/1")
    names = {e["name"] for e in entities if e["entity_type"] == "PERSON"}
    assert "Mr. John Doe" in names
    assert "Justice Kumar" in names
    assert "Dr. A. B. Smith" in names


def test_extract_entities_from_text_courts():
    text = "The case was heard by the Delhi High Court and the Supreme Court of India."
    entities = _extract_entities_from_text(text, "https://example.com/doc/2")
    courts = {e["name"] for e in entities if e["entity_type"] == "COURT"}
    assert any("Delhi High Court" in c for c in courts)


def test_extract_entities_from_text_laws():
    text = "The Indian Penal Code, 1860 and the Constitution of India apply."
    entities = _extract_entities_from_text(text, "https://example.com/doc/3")
    laws = {e["name"] for e in entities if e["entity_type"] == "LAW"}
    assert any("Indian Penal Code" in l for l in laws)


def test_extract_entities_from_text_sections():
    text = "Section 420 of the Indian Penal Code was invoked."
    entities = _extract_entities_from_text(text, "https://example.com/doc/4")
    sections = {e["name"] for e in entities if e["entity_type"] == "SECTION"}
    assert any("Section 420" in s for s in sections)


def test_extract_entities_dedupes():
    text = "Mr. John Doe and Mr. John Doe appeared in court."
    entities = _extract_entities_from_text(text, "https://example.com/doc/5")
    person_entities = [e for e in entities if e["entity_type"] == "PERSON"]
    assert len(person_entities) == 1


def test_extract_relationships_from_text():
    text = (
        "Mr. John Doe filed a petition against Dr. Jane Smith. "
        "The case was heard by Justice Kumar at Delhi High Court."
    )
    entities = _extract_entities_from_text(text, "https://example.com/doc/6")
    entity_map = {
        e["normalized_name"].lower(): e["entity_id"] for e in entities
    }

    relationships = _extract_relationships_from_text(text, entities, "https://example.com/doc/6")
    types = {r["relationship_type"] for r in relationships}

    # Should find at least MENTIONS or more specific types.
    assert len(relationships) > 0
    assert all(r["relationship_type"] in {"HEARD_BY", "FILED_BY", "AGAINST", "REPRESENTED_BY", "ADVOCATES_FOR", "GOVERNED_BY", "INVOKES", "HEARD_AT", "CITES", "MENTIONS"} for r in relationships)


def test_extract_relationships_empty():
    relationships = _extract_relationships_from_text("No entities here.", [], "https://example.com/doc/7")
    assert relationships == []


def test_build_text_chunk():
    chunk = _build_text_chunk(
        title="Test Judgment",
        url="https://indiankanoon.org/doc/12345/",
        content="This is the judgment text.",
        source_label="indian_kanoon",
    )
    assert "Test Judgment" in chunk
    assert "https://indiankanoon.org/doc/12345/" in chunk
    assert "This is the judgment text." in chunk
    assert "indian_kanoon" in chunk


def test_search_result_shape():
    result = SearchResult(
        title="Test Case",
        url="https://indiankanoon.org/doc/12345/",
        snippet="A snippet",
        source="indian_kanoon",
        retrieval_timestamp="2026-01-01T00:00:00Z",
        raw={"doc_id": "12345"},
    )
    assert result.title == "Test Case"
    assert result.url == "https://indiankanoon.org/doc/12345/"
    assert result.source == "indian_kanoon"
