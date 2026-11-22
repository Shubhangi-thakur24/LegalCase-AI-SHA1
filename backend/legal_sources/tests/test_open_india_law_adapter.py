import pytest
from backend.legal_sources.adapters.open_india_law import OpenIndiaLawSourceAdapter
from backend.legal_sources.registry import get_source, OPEN_INDIA_LAW
from backend.legal_sources.adapters import get_adapter

def run_sync(coro):
    """Advance a coroutine without blocking on Windows event loops."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("Coroutine did not complete synchronously")

def test_open_india_law_descriptor_registered():
    desc = get_source(OPEN_INDIA_LAW)
    assert desc is not None
    assert desc.source_id == "open_india_law"
    assert "Open India Law" in desc.display_name
    assert desc.permits_indexing is True
    assert desc.permits_local_reproduction is True

def test_factory_returns_open_india_law_adapter():
    adapter = get_adapter(OPEN_INDIA_LAW)
    assert isinstance(adapter, OpenIndiaLawSourceAdapter)
    assert adapter.source_id == OPEN_INDIA_LAW
    assert adapter.permits_import is True

def test_open_india_law_adapter_search():
    desc = get_source(OPEN_INDIA_LAW)
    adapter = OpenIndiaLawSourceAdapter(desc)
    page = run_sync(adapter.search("anticipatory bail section 438", page=1, page_size=5))
    assert page.source_id == "open_india_law"
    assert len(page.results) > 0
    first = page.results[0]
    assert first.source_url is not None
    assert "438" in ((first.excerpt or "") + first.title)

def test_open_india_law_adapter_document_and_import():
    desc = get_source(OPEN_INDIA_LAW)
    adapter = OpenIndiaLawSourceAdapter(desc)
    doc_id = "open:statute:crpc_sec_438"
    detail = run_sync(adapter.get_document(doc_id))
    assert detail.source_document_id == doc_id
    assert "438" in detail.title

    content = run_sync(adapter.get_content(doc_id))
    assert content.text is not None
    assert "Section 438" in content.text

    fetched = run_sync(adapter.fetch_for_import(doc_id))
    assert fetched.filename.endswith(".md")
    assert fetched.content_type == "text/markdown"
    assert fetched.metadata["license"] == "CC BY 4.0"
