import pytest
from backend.knowledge_graph.nlp.citation_extractor import (
    extract_judicial_citations,
    extract_statutory_invocations,
)
from backend.knowledge_graph.nlp.bilingual_entity_extractor import BilingualLegalEntityExtractor


def test_extract_judicial_citations_english():
    text = (
        "In Kesavananda Bharati v. State of Kerala, AIR 1973 SC 1461, the 13-judge bench "
        "laid down the basic structure doctrine. Later in Navtej Singh Johar, (2018) 10 SCC 1, "
        "and Romesh Thappar [1950] SCR 88, the court reiterated fundamental rights. "
        "Recently in 2024 INSC 152 the landmark principle was followed."
    )
    citations = extract_judicial_citations(text)
    canons = {c.canonical_citation for c in citations}

    assert "AIR 1973 SC 1461" in canons
    assert "(2018) 10 SCC 1" in canons
    assert "[1950] 1 SCR 88" in canons or "[1950] SCR 88" in canons
    assert "2024 INSC 152" in canons


def test_extract_statutory_invocations_english():
    text = (
        "The applicant is charged under Section 302 of the Indian Penal Code and Section 482 CrPC. "
        "The cheque dishonour complaint was filed under Section 138 of the Negotiable Instruments Act. "
        "The right to life is protected under Article 21 of the Constitution of India."
    )
    invocations = extract_statutory_invocations(text)
    codes = {inv.act_code for inv in invocations}

    assert "IPC" in codes
    assert "CrPC" in codes
    assert "NIA" in codes
    assert "CONST" in codes

    ipc_sec = next(inv for inv in invocations if inv.act_code == "IPC")
    assert ipc_sec.section_number == "Section 302"
    assert "Indian Penal Code" in ipc_sec.act_name_en

    nia_sec = next(inv for inv in invocations if inv.act_code == "NIA")
    assert nia_sec.section_number == "Section 138"

    const_art = next(inv for inv in invocations if inv.act_code == "CONST")
    assert const_art.section_number == "Article 21"


def test_extract_statutory_invocations_hindi():
    text = (
        "अभियुक्त पर भारतीय दंड संहिता की धारा 302 लगाई गई है। "
        "यह याचिका दंड प्रक्रिया संहिता की धारा 482 के अधीन दाखिल की गई है। "
        "चेक अनादर के मामले में परक्राम्य लिखत अधिनियम की धारा 138 लागू होती है। "
        "संविधान के अनुच्छेद 21 के तहत जीवन का अधिकार मौलिक अधिकार है।"
    )
    invocations = extract_statutory_invocations(text)
    codes = {inv.act_code for inv in invocations}

    assert "IPC" in codes
    assert "CrPC" in codes
    assert "NIA" in codes
    assert "CONST" in codes

    ipc_inv = next(inv for inv in invocations if inv.act_code == "IPC")
    assert "302" in ipc_inv.section_number
    assert "भारतीय दंड संहिता" in ipc_inv.act_name_hi


def test_bilingual_entity_extractor():
    extractor = BilingualLegalEntityExtractor()
    text = (
        "The Supreme Court of India in AIR 1973 SC 1461 examined Article 21 and Section 302 IPC. "
        "इलाहाबाद उच्च न्यायालय में भारतीय दंड संहिता की धारा 302 के तहत अपील दायर की गई।"
    )
    entities = extractor.extract_entities(text)
    types = {e.entity_type for e in entities}

    assert "Precedent" in types
    assert "Statute" in types
    assert "Section" in types
    assert "Court" in types

    # Verify Courts
    courts = [e for e in entities if e.entity_type == "Court"]
    court_names = {c.normalized_name for c in courts}
    assert "Supreme Court of India" in court_names
    assert "Allahabad High Court" in court_names


if __name__ == "__main__":
    test_extract_judicial_citations_english()
    test_extract_statutory_invocations_english()
    test_extract_statutory_invocations_hindi()
    test_bilingual_entity_extractor()
    print("ALL BILINGUAL CITATION & ENTITY TESTS PASSED!")
