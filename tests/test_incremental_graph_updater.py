import pytest
from backend.knowledge_graph.incremental_updater import IncrementalGraphUpdater


def run_coro(coro):
    """Synchronous stepper to run coroutines safely without IOCP socket conflicts."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value


def test_incremental_graph_updater_on_document_upload():
    updater = IncrementalGraphUpdater()

    # Step 1: Upload a document in Hindi mentioning Section 302 IPC
    doc1_text = (
        "अभियुक्त के विरुद्ध पुलिस थाना सदर में भारतीय दंड संहिता की धारा 302 के अंतर्गत प्रथम सूचना रिपोर्ट दर्ज की गई। "
        "उच्चतम न्यायालय के निर्णय AIR 1973 SC 1461 का संदर्भ दिया गया।"
    )

    res1 = run_coro(
        updater.update_from_document(
            document_id="doc_101",
            case_id="case_criminal_01",
            case_title="State v. Ramesh",
            text=doc1_text,
            security_level="RESTRICTED",
            language="hi",
        )
    )

    assert res1.case_id == "case_criminal_01"
    assert "AIR 1973 SC 1461" in res1.new_precedents
    assert any("302" in s for s in res1.new_sections)

    # Step 2: Ingest an incremental interim order in the same case adding Section 482 CrPC
    doc2_text = (
        "Subsequent application filed under Section 482 CrPC seeking quashing of criminal proceedings. "
        "Relying on Navtej Singh Johar, (2018) 10 SCC 1."
    )

    res2 = run_coro(
        updater.update_from_document(
            document_id="doc_102",
            case_id="case_criminal_01",
            case_title="State v. Ramesh",
            text=doc2_text,
            security_level="RESTRICTED",
            language="en",
        )
    )

    assert "(2018) 10 SCC 1" in res2.new_precedents
    assert any("482" in s for s in res2.new_sections)

    # Step 3: Verify the unified case graph holds both documents' legal milestones
    graph = run_coro(updater.bridge.get_interconnected_case_graph("case_criminal_01"))
    citations_in_graph = {n["label"] for n in graph.nodes if n["type"] == "Precedent"}

    assert "AIR 1973 SC 1461" in citations_in_graph
    assert "(2018) 10 SCC 1" in citations_in_graph


if __name__ == "__main__":
    test_incremental_graph_updater_on_document_upload()
    print("ALL INCREMENTAL GRAPH UPDATER TESTS PASSED!")
