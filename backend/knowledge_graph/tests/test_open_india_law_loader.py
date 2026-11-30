from __future__ import annotations

import json
from pathlib import Path

from backend.knowledge_graph.datasets.open_india_law_loader import OpenIndiaLawLoader


def test_parse_legislation_prevents_split_section_collisions():
    loader = OpenIndiaLawLoader()
    part_0 = {
        "act_id": "IND_central_1882_04",
        "title": "Transfer of Property Act, 1882",
        "chapter": "V",
        "section_number": "105",
        "section_title": "Lease defined",
        "text": "A lease of immoveable property is a transfer of a right to enjoy such property...",
        "state": "central",
        "year": 1882,
        "source_url": None,
    }
    part_1 = {
        **part_0,
        "text": "106. Duration of certain leases in absence of written contract...",
    }

    r0 = loader.parse_legislation_record(part_0, part_index=0)
    r1 = loader.parse_legislation_record(part_1, part_index=1)

    assert r0.doc_id == "statute:ind_central_1882_04_sec_105_p0"
    assert r1.doc_id == "statute:ind_central_1882_04_sec_105_p1"
    assert r0.doc_id != r1.doc_id
    assert r0.source_type == "STATUTE"
    assert r0.section_number == "105"
    assert r0.metadata["license"] == "CC-BY-4.0"


def test_parse_judgment_chunk_backfills_citation_and_sanitizes_year():
    loader = OpenIndiaLawLoader()
    raw = {
        "case_id": "DHC_2024_1234",
        "chunk_id": "DHC_2024_1234_000",
        "title": "ABC v. State of NCT of Delhi",
        "court": "Delhi High Court",
        "court_type": "high_court",
        "year": 2030,  # Guard against out-of-range upstream date anomalies
        "citation": None,  # High Court rows often omit structured citation
        "section_type": "RATIO_DECIDENDI",
        "section_priority": 95,
        "judges": ["Justice X"],
        "text": "[Court: Delhi HC] Neutral Citation: 2024:DHC:1234. Under Section 482 BNSS...",
        "text_original": "Neutral Citation: 2024:DHC:1234. Under Section 482 BNSS, bail is considered.",
        "acts_referenced": ["Bharatiya Nagarik Suraksha Sanhita, 2023"],
        "cases_cited": ["(2020) 5 SCC 1"],
        "source_pdf_url": "https://indian-high-court-judgments.s3.amazonaws.com/example.pdf",
    }

    record = loader.parse_judgment_chunk(raw)
    assert record.doc_id == "judgment:dhc_2024_1234_000"
    assert record.source_type == "JUDGMENT"
    assert record.citation == "2024:DHC:1234"
    assert record.year == 2024
    assert record.text.startswith("Neutral Citation:")
    assert record.metadata["section_priority"] == 95


def test_parse_tribunal_record_and_stream_jsonl(tmp_path: Path):
    loader = OpenIndiaLawLoader()
    jsonl_path = tmp_path / "tribunals.jsonl"
    rows = [
        {
            "forum": "NCLT",
            "bench": "Indore Bench",
            "case_number": "CP (IB) 45/MP/2024",
            "title": "Operational Creditor v. Corporate Debtor",
            "decision_date": "2024-08-12",
            "pdf_url": "https://tribunals.vaquill.ai/nclt/45.pdf",
        }
    ]
    jsonl_path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")

    records = list(loader.iter_jsonl(jsonl_path, subset="tribunals"))
    assert len(records) == 1
    assert records[0].doc_id == "tribunal:nclt_cp_ib_45_mp_2024"
    assert records[0].source_type == "TRIBUNAL"
    assert records[0].content_mode == "METADATA_ONLY"
    assert records[0].year == 2024