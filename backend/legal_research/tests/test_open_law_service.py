"""TDD tests for Open India Law legal library service (Task 4)."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.knowledge_graph.datasets.open_india_law_loader import (
    OpenIndiaLawLoader,
    RawLegalRecord,
)
from backend.legal_research.open_law_service import (
    _map_record_to_catalog_payload,
    search_open_law_catalog,
    search_verified_catalog,
)
from backend.legal_research.ingestion_service import (
    CompletenessStatus,
    VerificationStatus,
    content_ingestion_pipeline,
)


def make_provision_record():
    """Create a sample RawLegalRecord for a statute provision."""
    return RawLegalRecord(
        doc_id="statute:ind_central_1973_02_sec_438_p0",
        source_type="STATUTE",
        title_en="Code of Criminal Procedure, 1973 \u2014 Section 438: Anticipatory Bail",
        text="Section 438. Direction for grant of bail to person apprehending arrest...",
        court=None,
        jurisdiction="central",
        year=1973,
        citation="Code of Criminal Procedure, 1973, s. 438",
        act_id="ind_central_1973_02",
        chapter="XXXIX",
        section_number="438",
        section_title="Anticipatory Bail",
        source_url="https://indiacode.nic.in/handle/123456789/1596",
        pdf_url=None,
        mirror_url=None,
        source_publisher="India Code / Official Gazette",
        content_mode="FULL_TEXT",
        metadata={
            "license": "CC-BY-4.0",
            "attribution": "Vaquill AI / Open India Law (CC BY 4.0)...",
            "part_index": 0,
            "in_force": True,
            "act_title": "Code of Criminal Procedure, 1973",
        },
    )


def make_judgment_record():
    """Create a sample RawLegalRecord for a judgment."""
    return RawLegalRecord(
        doc_id="judgment:dhc_2024_1234_000",
        source_type="JUDGMENT",
        title_en="ABC v. State of NCT of Delhi",
        text="Neutral Citation: 2024:DHC:1234. Under Section 482 BNSS, bail is considered. " * 20,
        court="Delhi High Court",
        jurisdiction="India",
        year=2024,
        citation="2024:DHC:1234",
        judges=["Justice X"],
        acts_referenced=["Bharatiya Nagarik Suraksha Sanhita, 2023"],
        cases_cited=["(2020) 5 SCC 1"],
        source_url="https://delhihighcourt.nic.in/judgment",
        pdf_url="https://delhihighcourt.nic.in/judgment.pdf",
        mirror_url=None,
        source_publisher="Delhi High Court",
        content_mode="FULL_TEXT",
        metadata={
            "license": "CC-BY-4.0",
            "attribution": "Vaquill AI / Open India Law (CC BY 4.0)...",
            "case_id": "DHC_2024_1234",
            "chunk_id": "DHC_2024_1234_000",
            "court_type": "high_court",
            "section_type": "RATIO_DECIDENDI",
            "section_priority": 95,
            "decision_date": "2024-01-15",
        },
    )


def test_map_record_to_catalog_payload_provision():
    """Test mapping a statute provision record to catalog payload."""
    record = make_provision_record()
    payload = _map_record_to_catalog_payload(record)

    assert payload["doc_id"] == "statute:ind_central_1973_02_sec_438_p0"
    assert payload["category"] == "bare_acts"
    assert payload["sub_category"] == "central"
    assert payload["court_or_authority"] == "Parliament of India"
    assert payload["citation_or_number"] == "Code of Criminal Procedure, 1973, s. 438"
    assert payload["publication_date"] == "1973"
    assert payload["copyright_license"] == "CC-BY-4.0"
    assert payload["verification_status"] == VerificationStatus.VERIFIED_OFFICIAL
    assert payload["completeness_status"] == CompletenessStatus.COMPLETE_FULL_TEXT
    assert "content_hash" in payload
    assert payload["metadata_json"]["act_id"] == "ind_central_1973_02"
    assert payload["metadata_json"]["section_number"] == "438"


def test_source_verification_rejects_lookalike_hosts():
    assert content_ingestion_pipeline.assess_source_verification(
        "https://indiacode.nic.in.attacker.example/document"
    ) == VerificationStatus.REQUIRES_REVIEW
    assert content_ingestion_pipeline.assess_source_verification(
        "https://indiacode.nic.in/document"
    ) == VerificationStatus.VERIFIED_OFFICIAL


def test_map_record_to_catalog_payload_judgment():
    """Test mapping a judgment record to catalog payload."""
    record = make_judgment_record()
    payload = _map_record_to_catalog_payload(record)

    assert payload["doc_id"] == "judgment:dhc_2024_1234_000"
    assert payload["category"] == "high_courts"
    assert payload["sub_category"] == "Delhi High Court"
    assert payload["court_or_authority"] == "Delhi High Court"
    assert payload["citation_or_number"] == "2024:DHC:1234"
    assert payload["publication_date"] == "2024"
    assert payload["copyright_license"] == "CC-BY-4.0"
    assert payload["verification_status"] == VerificationStatus.VERIFIED_OFFICIAL
    assert payload["completeness_status"] == CompletenessStatus.COMPLETE_FULL_TEXT
    assert "content_hash" in payload
    assert payload["metadata_json"]["case_id"] == "DHC_2024_1234"
    assert payload["metadata_json"]["court_type"] == "high_court"
    assert payload["metadata_json"]["section_priority"] == 95


def test_map_record_to_catalog_payload_supreme_court():
    """Test Supreme Court judgment maps to supreme_court category."""
    record = make_judgment_record()
    record.court = "Supreme Court of India"
    record.metadata["court_type"] = "supreme_court"
    payload = _map_record_to_catalog_payload(record)

    assert payload["category"] == "supreme_court"
    assert payload["court_or_authority"] == "Supreme Court of India"


def test_map_record_to_catalog_payload_tribunal():
    """Test tribunal record maps to tribunals category."""
    record = RawLegalRecord(
        doc_id="tribunal:nclt_cp_ib_45_mp_2024",
        source_type="TRIBUNAL",
        title_en="Operational Creditor v. Corporate Debtor",
        text="",
        court="NCLT (Indore Bench)",
        jurisdiction="India",
        year=2024,
        citation="CP (IB) 45/MP/2024",
        judges=[],
        source_url=None,
        pdf_url="https://tribunals.vaquill.ai/nclt/45.pdf",
        mirror_url=None,
        source_publisher="NCLT / Open India Law",
        content_mode="METADATA_ONLY",
        metadata={
            "license": "CC-BY-4.0",
            "attribution": "Vaquill AI / Open India Law (CC BY 4.0)...",
            "forum": "NCLT",
            "bench": "Indore Bench",
            "case_number": "CP (IB) 45/MP/2024",
            "decision_date": "2024-08-12",
            "is_reasoned_order": True,
        },
    )
    payload = _map_record_to_catalog_payload(record)

    assert payload["category"] == "tribunals"
    assert payload["sub_category"] == "nclt"
    assert payload["completeness_status"] == CompletenessStatus.METADATA_ONLY
    assert payload["verification_status"] == VerificationStatus.VERIFIED_AUTHORIZED
    assert payload["metadata_json"]["forum"] == "NCLT"


def test_map_record_to_catalog_payload_regulation():
    """Test regulation record maps to regulations category."""
    record = make_provision_record()
    record.source_type = "REGULATION"
    record.jurisdiction = "sebi"
    payload = _map_record_to_catalog_payload(record)

    assert payload["category"] == "regulations"
    assert payload["sub_category"] == "sebi"


@pytest.mark.asyncio
async def test_search_open_law_catalog_returns_list():
    """Test search_open_law_catalog returns list (mocked session)."""
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_session.execute.return_value = mock_result

    results = await search_open_law_catalog(mock_session, "bail", limit=5)
    assert isinstance(results, list)
    assert len(results) == 0


@pytest.mark.asyncio
async def test_search_open_law_catalog_category_filter():
    """Test search_open_law_catalog with category filter (mocked session)."""
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_session.execute.return_value = mock_result

    results = await search_open_law_catalog(mock_session, None, category="bare_acts", limit=10)
    assert isinstance(results, list)


@pytest.mark.asyncio
async def test_search_open_law_catalog_year_filter():
    """Test search_open_law_catalog with year filter."""
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_session.execute.return_value = mock_result

    results = await search_open_law_catalog(mock_session, "test", year=2024, limit=10)
    assert isinstance(results, list)


@pytest.mark.asyncio
async def test_search_open_law_catalog_court_filter():
    """Test search_open_law_catalog with court filter."""
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []
    mock_session.execute.return_value = mock_result

    results = await search_open_law_catalog(mock_session, "test", court="Delhi", limit=10)
    assert isinstance(results, list)


@pytest.mark.asyncio
async def test_verified_catalog_search_excludes_unverified_and_sourceless_records():
    mock_session = AsyncMock()
    count_result = MagicMock()
    count_result.scalar_one.return_value = 0
    rows_result = MagicMock()
    rows_result.scalars.return_value.all.return_value = []
    mock_session.execute.side_effect = [count_result, rows_result]

    rows, total = await search_verified_catalog(mock_session, "bail")

    query = str(mock_session.execute.call_args_list[-1].args[0]).lower()
    assert rows == []
    assert total == 0
    assert "verification_status in" in query
    assert "source_url is not null" in query
    assert "source_identifier not like" in query
