from __future__ import annotations

import pytest

from backend.legal_sources.adapters import get_adapter
from backend.legal_sources.adapters.open_india_law import OpenIndiaLawSourceAdapter
from backend.legal_sources.registry import OPEN_INDIA_LAW, get_source
from backend.legal_sources.schemas import (
    ContentAccess,
    HealthStatus,
    SearchFilters,
    SourceType,
)


def test_open_india_law_registered_and_factory_wired():
    desc = get_source(OPEN_INDIA_LAW)
    assert desc is not None
    assert desc.source_id == "open_india_law"
    assert desc.permits_indexing is True
    assert desc.permits_local_reproduction is True
    assert desc.permits_redistribution is True

    adapter = get_adapter(OPEN_INDIA_LAW, enabled=True)
    assert isinstance(adapter, OpenIndiaLawSourceAdapter)
    assert adapter.permits_import is True


@pytest.mark.asyncio
async def test_open_india_law_adapter_search_read_and_import(monkeypatch):
    desc = get_source(OPEN_INDIA_LAW)
    assert desc is not None
    adapter = OpenIndiaLawSourceAdapter(desc, enabled=True)

    mp_uri = adapter.resolve_hf_partition(
        SearchFilters(document_type=SourceType.JUDGMENT, court="Madhya Pradesh")
    )
    assert "in_hc_madhya_pradesh_judgments.parquet" in mp_uri

    async def fake_query(*args, **kwargs):
        return [
            {
                "act_id": "IND_central_2023_45",
                "title": "Bharatiya Nagarik Suraksha Sanhita, 2023",
                "section_number": "482",
                "section_title": "Direction for grant of bail to person apprehending arrest",
                "text_original": "When any person has reason to believe that he may be arrested...",
                "year": 2023,
                "source_url": "https://www.indiacode.nic.in/",
            }
        ]

    monkeypatch.setattr(adapter, "_query_local_or_hf", fake_query)

    page = await adapter.search("anticipatory bail 482", page=1, page_size=5)
    assert page.source_id == "open_india_law"
    assert len(page.results) == 1
    first = page.results[0]
    assert first.source_document_id == "open:statute:IND_central_2023_45_sec_482"
    assert first.permits_import is True

    detail = await adapter.get_document(first.source_document_id)
    assert "Section 482" in detail.title
    assert detail.raw_metadata["license"] == "CC-BY-4.0"

    content = await adapter.get_content(first.source_document_id)
    assert content.content_access == ContentAccess.FULL_TEXT_READABLE
    assert content.text is not None and "may be arrested" in content.text

    fetched = await adapter.fetch_for_import(first.source_document_id)
    assert fetched.filename.endswith(".md")
    assert fetched.metadata["license"] == "CC-BY-4.0"
    assert b"Section 482" in fetched.content

    health = await adapter.health_check()
    assert health.status == HealthStatus.HEALTHY
