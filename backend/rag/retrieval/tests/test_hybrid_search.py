from backend.rag.retrieval.hybrid_search import HybridSearch


class StubKeywordSearch:
    def __init__(self, items):
        self.items = items

    def search(self, **kwargs):
        return self.items


def test_reciprocal_rank_fusion_ranks_exact_statute_match_higher():
    hs = HybridSearch(
        keyword_search=StubKeywordSearch([]),
        semantic_weight=0.5,
        keyword_weight=0.5,
    )

    dense_results = [
        {
            "chunk_id": "c1",
            "text": "The respondent failed to appear on 12.04.2023.",
            "document_id": "doc1",
            "page_number": 1,
        },
        {
            "chunk_id": "c2",
            "text": "The petitioner filed application under Section 438 CrPC for anticipatory bail.",
            "document_id": "doc1",
            "page_number": 2,
        },
    ]

    # Without query boost, c1 has higher rank (rank 1 vs rank 2)
    fused_raw = hs.reciprocal_rank_fusion(dense_results, [], top_k=2)
    assert fused_raw[0]["chunk_id"] == "c1"

    # With query focusing on Section 438, c2 receives the legal boost and is ranked first!
    fused_boosted = hs.reciprocal_rank_fusion(
        dense_results,
        [],
        top_k=2,
        query="What are the grounds for anticipatory bail under Section 438?",
    )
    assert fused_boosted[0]["chunk_id"] == "c2"
    assert fused_boosted[0]["score"] > fused_boosted[1]["score"]
