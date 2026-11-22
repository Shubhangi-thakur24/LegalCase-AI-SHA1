import pytest
from backend.knowledge_graph.nlp.citation_extractor import (
    extract_judicial_citations,
    LegalCitation,
)

def test_extract_high_court_neutral_citations():
    text = "As observed in 2024:DHC:1234 and affirmed in 2024:KER:5678-DB, bail is standard."
    cites = extract_judicial_citations(text)
    assert len(cites) >= 2
    dhc = next(c for c in cites if "DHC" in c.canonical_citation)
    assert dhc.year == 2024
    assert dhc.court == "Delhi High Court"
    assert dhc.reporter == "NEUTRAL_HC"

    ker = next(c for c in cites if "KER" in c.canonical_citation)
    assert ker.year == 2024
    assert ker.court == "Kerala High Court"
    assert ker.reporter == "NEUTRAL_HC"

def test_extract_scc_online_and_manu_citations():
    text = "Refer to 2024 SCC OnLine Del 4567 and MANU/SC/0123/2023."
    cites = extract_judicial_citations(text)
    assert any(c.reporter == "SCC_ONLINE" for c in cites)
    assert any(c.reporter == "MANU" for c in cites)

def test_extract_tribunal_citations():
    text = "The order in 2023 NCLT 890 settled the insolvency resolution."
    cites = extract_judicial_citations(text)
    assert any("NCLT" in c.canonical_citation for c in cites)
