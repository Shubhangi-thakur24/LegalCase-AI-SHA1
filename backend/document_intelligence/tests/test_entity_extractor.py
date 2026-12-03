from backend.document_intelligence.entity_extractor import LegalEntityExtractor


def test_entity_extractor_section():
    extractor = LegalEntityExtractor()
    text = "As per Section 123 of the Act"
    entities = extractor.extract(text)
    assert len(entities) > 0
    assert any(e["label"] == "SECTION" for e in entities)
