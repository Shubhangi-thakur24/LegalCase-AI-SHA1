import pytest
from backend.knowledge_graph.interconnection import CaseSubgraphBridge
from backend.knowledge_graph.nlp.citation_extractor import (
    LegalCitation,
    StatutoryInvocation,
)


def run_coro(coro):
    """Synchronous stepper to run coroutines safely without IOCP socket conflicts."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value


def test_case_subgraph_linking_and_peer_interconnection():
    bridge = CaseSubgraphBridge()

    # Case 1: Environmental writ petition citing Kesavananda Bharati & Article 21
    case1_id = "case_env_001"
    citations_case1 = [
        LegalCitation(
            raw_text="AIR 1973 SC 1461",
            canonical_citation="AIR 1973 SC 1461",
            reporter="AIR",
            year=1973,
            court="Supreme Court of India",
        )
    ]
    sections_case1 = [
        StatutoryInvocation(
            raw_text="Article 21",
            act_code="CONST",
            act_name_en="Constitution of India, 1950",
            act_name_hi="भारत का संविधान, 1950",
            section_number="Article 21",
            language="en",
        )
    ]

    res1 = run_coro(
        bridge.link_case(
            case_id=case1_id,
            case_title="Ganga Pollution Writ",
            citations=citations_case1,
            sections=sections_case1,
        )
    )

    assert res1.case_id == case1_id
    assert "AIR 1973 SC 1461" in res1.connected_precedents
    assert "CONST Article 21" in res1.connected_sections
    # Initially no peers
    assert len(res1.peer_case_ids) == 0

    # Case 2: Privacy / Fundamental rights case also citing Kesavananda Bharati
    case2_id = "case_privacy_002"
    citations_case2 = [
        LegalCitation(
            raw_text="AIR 1973 SC 1461",
            canonical_citation="AIR 1973 SC 1461",
            reporter="AIR",
            year=1973,
            court="Supreme Court of India",
        )
    ]
    sections_case2 = [
        StatutoryInvocation(
            raw_text="Article 14",
            act_code="CONST",
            act_name_en="Constitution of India, 1950",
            act_name_hi="भारत का संविधान, 1950",
            section_number="Article 14",
            language="en",
        )
    ]

    res2 = run_coro(
        bridge.link_case(
            case_id=case2_id,
            case_title="Data Surveillance Petition",
            citations=citations_case2,
            sections=sections_case2,
        )
    )

    # Case 2 should discover Case 1 through the shared AIR 1973 SC 1461 precedent!
    assert case1_id in res2.peer_case_ids

    # Query Case 1 again to verify bidirectional retrieval
    graph1 = run_coro(bridge.get_interconnected_case_graph(case1_id))
    node_labels = {n["label"] for n in graph1.nodes}
    assert "Ganga Pollution Writ" in node_labels
    assert "AIR 1973 SC 1461" in node_labels


if __name__ == "__main__":
    test_case_subgraph_linking_and_peer_interconnection()
    print("ALL GRAPH INTERCONNECTION TESTS PASSED!")
