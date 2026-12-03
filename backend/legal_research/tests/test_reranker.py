from backend.legal_research.reranker import Reranker


def test_reranker_basic():
    reranker = Reranker()
    result = reranker.rerank([{"text": "a"}, {"text": "b"}], top_k=1)
    assert len(result) == 1
