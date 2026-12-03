from __future__ import annotations

from backend.knowledge_graph.nlp.citation_extractor import (
    CitationExtractor,
    LegalCitation,
    extract_citations,
)


def test_extract_supreme_court_and_high_court_neutral_citations():
    text = (
        "Relying on 2024:DHC:1234, 2024:KER:5678-DB, 2024:MPHC-IND:99-DB, "
        "2023/BHC/9012, and 2024 INSC 45, the petition is maintainable."
    )
    cites = extract_citations(text)
    by_code = {c.court_code: c for c in cites if c.court_code}

    assert "DHC" in by_code
    assert by_code["DHC"].year == 2024
    assert by_code["DHC"].court == "Delhi High Court"
    assert by_code["DHC"].reporter == "NEUTRAL_HC"

    assert "KER" in by_code
    assert by_code["KER"].court == "Kerala High Court"
    assert by_code["KER"].bench_tag == "DB"

    assert "MPHC-IND" in by_code
    assert by_code["MPHC-IND"].court == "High Court of Madhya Pradesh (Indore Bench)"
    assert by_code["MPHC-IND"].bench_tag == "DB"

    assert "BHC" in by_code
    assert by_code["BHC"].court == "Bombay High Court"

    assert "INSC" in by_code
    assert by_code["INSC"].court == "Supreme Court of India"
    assert by_code["INSC"].reporter == "NEUTRAL_SC"


def test_extract_scc_online_and_manu_citations():
    text = "Refer to 2024 SCC OnLine Del 4567 and MANU/SC/0123/2023."
    cites = extract_citations(text)
    assert any(
        c.reporter == "SCC_ONLINE"
        and c.year == 2024
        and c.court == "Delhi High Court"
        for c in cites
    )
    assert any(
        c.reporter == "MANU"
        and c.year == 2023
        and c.court == "Supreme Court of India"
        for c in cites
    )


def test_extract_tribunal_citations():
    text = "The orders in 2023 NCLT 890, 2022 ITAT 412, and 2024 NGT 19 settled the dispute."
    cites = extract_citations(text)
    assert any(c.court_code == "NCLT" and c.reporter == "TRIBUNAL" and c.year == 2023 for c in cites)
    assert any(c.court_code == "ITAT" and c.reporter == "TRIBUNAL" and c.year == 2022 for c in cites)
    assert any(c.court_code == "NGT" and c.reporter == "TRIBUNAL" and c.year == 2024 for c in cites)


def test_extract_traditional_reporters_and_deduplication():
    text = (
        "In (2020) 5 SCC 1 and AIR 1973 SC 1461 (and again (2020) 5 SCC 1), "
        "the basic structure doctrine was affirmed."
    )
    extractor = CitationExtractor()
    all_cites = extractor.extract(text)
    unique_cites = extractor.extract_unique(text)

    assert len(all_cites) == 3
    assert len(unique_cites) == 2
    assert isinstance(unique_cites[0], LegalCitation)