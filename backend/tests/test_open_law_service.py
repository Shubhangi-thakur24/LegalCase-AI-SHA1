from __future__ import annotations

import io
import json
from pathlib import Path

from PIL import Image
import pytest
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker

from backend.api.library_media import sanitize_and_encode_webp
from backend.database.models.library_catalog import LibraryCatalogDocument
from backend.legal_research.open_law_service import (
    count_open_law_catalog,
    ingest_open_law_judgment,
    ingest_open_law_provision,
    ingest_open_law_tribunal_record,
    search_open_law_catalog,
)
from scripts.ingest_open_india_law import run_ingestion


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


@compiles(UUID, "sqlite")
def _compile_uuid_sqlite(type_, compiler, **kw):
    return "CHAR(36)"


class _AsyncSessionShim:
    """Thin async wrapper around a SQLAlchemy sync Session for SQLite unit tests."""

    def __init__(self, sync_session: Session) -> None:
        self._sync = sync_session

    def add(self, instance) -> None:
        self._sync.add(instance)

    async def execute(self, statement, params=None):
        return self._sync.execute(statement, params or {})

    async def flush(self) -> None:
        self._sync.flush()

    async def commit(self) -> None:
        self._sync.commit()


@pytest.fixture
def catalog_session():
    engine = create_engine("sqlite:///:memory:")
    LibraryCatalogDocument.__table__.create(engine, checkfirst=True)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
    sync_sess = SessionLocal()
    try:
        yield _AsyncSessionShim(sync_sess)
    finally:
        sync_sess.close()
        engine.dispose()


@pytest.mark.asyncio
async def test_ingest_and_search_open_law_provision_idempotent(catalog_session):
    item = {
        "act_id": "IND_central_2023_45",
        "title": "Bharatiya Nyaya Sanhita, 2023",
        "chapter": "XVII",
        "section_number": "318",
        "section_title": "Cheating",
        "text": (
            "Whoever, by deceiving any person, fraudulently or dishonestly induces "
            "the person so deceived to deliver any property to any person..."
        ),
        "state": "central",
        "year": 2023,
        "source_url": "https://www.indiacode.nic.in/",
    }

    doc1 = await ingest_open_law_provision(catalog_session, item, part_index=0)
    doc2 = await ingest_open_law_provision(catalog_session, item, part_index=0)

    assert doc1.doc_id == "statute:ind_central_2023_45_sec_318_p0"
    assert doc1.id == doc2.id
    assert doc1.category == "bare_acts"
    assert doc1.copyright_license == "CC-BY-4.0"

    total = await count_open_law_catalog(catalog_session, category="bare_acts")
    assert total == 1

    results = await search_open_law_catalog(
        catalog_session, query="fraudulently or dishonestly induces"
    )
    assert len(results) == 1
    assert results[0].doc_id == doc1.doc_id


@pytest.mark.asyncio
async def test_ingest_judgment_and_tribunal_records(catalog_session):
    judgment = {
        "case_id": "MPHC_2024_510",
        "chunk_id": "MPHC_2024_510_000",
        "title": "State of M.P. v. Ramesh Kumar",
        "court": "High Court of Madhya Pradesh",
        "court_type": "high_court",
        "year": 2024,
        "text_original": "Neutral Citation: 2024:MPHC-IND:510. Bail application under Section 482 BNSS.",
        "source_pdf_url": "https://indian-high-court-judgments.s3.amazonaws.com/mp510.pdf",
    }
    j_doc = await ingest_open_law_judgment(catalog_session, judgment)
    assert j_doc.category == "high_courts"
    assert j_doc.citation_or_number == "2024:MPHC-IND:510"

    tribunal = {
        "forum": "NCLT",
        "bench": "Indore Bench",
        "case_number": "CP (IB) 99/MP/2024",
        "title": "Financial Creditor v. Infra Ltd.",
        "decision_date": "2024-09-10",
        "pdf_url": "https://tribunals.vaquill.ai/nclt/99.pdf",
    }
    t_doc = await ingest_open_law_tribunal_record(catalog_session, tribunal)
    assert t_doc.category == "tribunals"
    assert t_doc.completeness_status == "METADATA_ONLY"


def test_note_image_sanitization_and_webp_encoding():
    buf = io.BytesIO()
    Image.new("RGBA", (2800, 1400), color=(30, 80, 140, 255)).save(buf, format="PNG")
    webp_bytes, width, height = sanitize_and_encode_webp(buf.getvalue())
    assert width == 2048
    assert height == 1024
    assert len(webp_bytes) > 0


@pytest.mark.asyncio
async def test_cli_dry_run_streaming_jsonl(tmp_path: Path):
    sample_jsonl = tmp_path / "central_acts_sample.jsonl"
    records = [
        {
            "act_id": "IND_central_1872_09",
            "title": "Indian Contract Act, 1872",
            "section_number": str(i),
            "section_title": f"Section {i} Heading",
            "text": f"Statutory text for section {i} of the Indian Contract Act, 1872.",
            "state": "central",
            "year": 1872,
        }
        for i in range(1, 6)
    ]
    sample_jsonl.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")

    stats = await run_ingestion(
        subset="central_acts",
        source_file=str(sample_jsonl),
        limit=5,
        batch_size=2,
        dry_run=True,
    )
    assert stats == {"seen": 5, "upserted": 5, "duplicates_skipped": 0}