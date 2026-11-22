import pytest
from backend.knowledge_graph.datasets.open_india_law_loader import OpenIndiaLawLoader

def test_parse_legislation_provision():
    loader = OpenIndiaLawLoader()
    raw = {
        "act_id": "IND_central_1860_45",
        "title": "Indian Penal Code, 1860",
        "chapter": "XVI",
        "section_number": "302",
        "section_title": "Punishment for murder",
        "text": "Whoever commits murder shall be punished with death, or imprisonment for life...",
        "state": "central",
        "year": 1860,
        "source_url": "https://www.indiacode.nic.in/handle/123456789/2263"
    }
    record = loader.parse_legislation_record(raw)
    assert record.doc_id == "statute:ind_central_1860_45_sec_302"
    assert record.source_type == "STATUTE"
    assert record.section_number == "302"
    assert "Indian Penal Code" in record.title_en
    assert record.metadata["state"] == "central"
    assert record.metadata["source_url"] == "https://www.indiacode.nic.in/handle/123456789/2263"

def test_parse_judgment_chunk():
    loader = OpenIndiaLawLoader()
    raw = {
        "case_id": "SC_2024_001",
        "chunk_id": "SC_2024_001_000",
        "title": "State of Maharashtra v. XYZ",
        "court": "Supreme Court of India",
        "court_type": "supreme_court",
        "year": 2024,
        "citation": "2024 INSC 123",
        "judges": ["D.Y. Chandrachud", "S.K. Kaul"],
        "text": "Section 438 of the CrPC governs anticipatory bail.",
        "acts_referenced": ["Code of Criminal Procedure, 1973"],
        "cases_cited": ["(2020) 5 SCC 1"]
    }
    record = loader.parse_judgment_chunk(raw)
    assert record.doc_id == "judgment:sc_2024_001_000"
    assert record.source_type == "JUDGMENT"
    assert record.citation == "2024 INSC 123"
    assert "Code of Criminal Procedure, 1973" in record.metadata["acts_referenced"]

def test_parse_tribunal_record():
    loader = OpenIndiaLawLoader()
    raw = {
        "case_id": "NCLT_2023_101",
        "case_number": "CP/101/2023",
        "title": "ABC Corp v. DEF Ltd",
        "bench": "Principal Bench New Delhi",
        "judges": ["Ramalingam Sudhakar"],
        "decision_date": "2023-05-15",
        "year": 2023,
        "doc_type": "judgment",
        "source_pdf_url": "https://nclt.gov.in/order/101.pdf"
    }
    record = loader.parse_tribunal_record(raw, forum="NCLT")
    assert record.doc_id == "tribunal:nclt_2023_101"
    assert record.source_type == "TRIBUNAL"
    assert record.court_or_authority == "NCLT Principal Bench New Delhi"
    assert record.metadata["source_url"] == "https://nclt.gov.in/order/101.pdf"

def test_legal_corpus_loader_open_india_law_integration(tmp_path):
    import json
    from backend.knowledge_graph.datasets.legal_corpus_loader import LegalCorpusLoader

    jsonl_file = tmp_path / "sample_acts.jsonl"
    sample_data = {
        "act_id": "IND_central_1872_9",
        "title": "Indian Contract Act, 1872",
        "section_number": "10",
        "section_title": "What agreements are contracts",
        "text": "All agreements are contracts if they are made by the free consent of parties...",
        "year": 1872
    }
    jsonl_file.write_text(json.dumps(sample_data) + "\n", encoding="utf-8")

    corpus_loader = LegalCorpusLoader()
    records = list(corpus_loader.load_open_india_law_records(jsonl_file, record_type="statute"))
    assert len(records) == 1
    assert records[0].doc_id == "statute:ind_central_1872_9_sec_10"
    assert records[0].section_number == "10"
