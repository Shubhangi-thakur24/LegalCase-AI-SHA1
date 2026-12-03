"""Tests for 1,00,000-scale bilingual KG ingestion with Neo4j primary and Supabase fallback."""

from __future__ import annotations

import pytest

from backend.knowledge_graph.batch_ingestor import BatchKnowledgeGraphIngestor, _detect_bilingual_lang
from backend.knowledge_graph.datasets.open_india_law_loader import RawLegalRecord
from scripts.ingest_open_india_law import OFFICIAL_CORPUS_SHARDS, run_100k_bilingual_ingestion


def _drive(coro):
    try:
        while True:
            coro.send(None)
    except StopIteration as exc:
        return exc.value


def test_bilingual_detection_hindi_and_english():
    assert _detect_bilingual_lang("भारतीय न्याय संहिता धारा 318") == "hi"
    assert _detect_bilingual_lang("Section 420 IPC -> BNS Section 318") == "en"
    assert _detect_bilingual_lang("भारतीय न्याय संहिता BNS Section 318") == "mixed"


def test_neo4j_primary_success_and_supabase_fallback(monkeypatch):
    records = [
        RawLegalRecord(
            doc_id="sc_2024_1",
            source_type="JUDGMENT",
            title_en="State v. Sharma / भारतीय न्याय संहिता वाद",
            text="अभियुक्त के विरुद्ध धारा 318 BNS के अंतर्गत निर्णय।",
            court="Supreme Court of India",
            year=2024,
            citation="2024 INSC 101",
            source_url="https://sci.gov.in/judgments/2024/101.pdf",
        )
    ]

    # 1. Neo4j healthy path
    class HealthySession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def run(self, query, params):
            assert "UNWIND $batch" in query
            assert params["batch"][0]["language"] == "mixed"
            assert params["batch"][0]["source_url"] == "https://sci.gov.in/judgments/2024/101.pdf"

    ingestor = BatchKnowledgeGraphIngestor()
    ingestor.driver = type("Driver", (), {"session": lambda self, database=None: HealthySession()})()
    res_neo = _drive(ingestor.ingest_open_law_records(records))
    assert res_neo["backend"] == "neo4j"
    assert res_neo["fallback_triggered"] is False
    assert res_neo["upserted"] == 1

    # 2. Neo4j connection fails -> automatic Supabase PostgreSQL fallback
    class BrokenSession:
        async def __aenter__(self):
            raise ConnectionError("Neo4j Aura connection timed out")

        async def __aexit__(self, *args):
            return False

    ingestor.driver = type("BrokenDriver", (), {"session": lambda self, database=None: BrokenSession()})()

    async def fake_supabase_batch(session, recs):
        return {"upserted": len(recs), "duplicates_skipped": 0}

    monkeypatch.setattr(
        "backend.legal_research.open_law_service.ingest_open_law_records_batch",
        fake_supabase_batch,
    )

    class DummyDBContext:
        async def __aenter__(self):
            return object()

        async def __aexit__(self, *args):
            return False

    res_sb = _drive(ingestor.ingest_open_law_records(records, session_factory=lambda: DummyDBContext()))
    assert res_sb["backend"] == "supabase_postgres"
    assert res_sb["fallback_triggered"] is True
    assert res_sb["upserted"] == 1


def test_100k_bilingual_orchestration_shards(monkeypatch):
    calls = []

    async def fake_run_ingestion(**kwargs):
        calls.append(kwargs)
        seen = min(kwargs["limit"], 25_000)
        return {"seen": seen, "upserted": seen, "duplicates_skipped": 0, "backend": "neo4j"}

    monkeypatch.setattr("scripts.ingest_open_india_law.run_ingestion", fake_run_ingestion)
    summary = _drive(run_100k_bilingual_ingestion(target_count=100_000, batch_size=500, dry_run=True))
    assert summary["target"] == 100_000
    assert summary["upserted"] == 100_000
    assert len(calls) == 4
    assert len(OFFICIAL_CORPUS_SHARDS) >= 10
