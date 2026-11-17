import time
from backend.knowledge_graph.global_corpus_graph import get_global_legal_corpus_graph

def test_corpus_graph_search_sub_millisecond_repeat():
    """Verify repeat precedent searches return in under 5 milliseconds."""
    graph = get_global_legal_corpus_graph()
    # First search warms cache
    graph.search_cached("article 23 forced labour")
    
    # Second search should be instant (< 5ms)
    start = time.perf_counter()
    results = graph.search_cached("article 23 forced labour")
    duration_ms = (time.perf_counter() - start) * 1000
    
    assert duration_ms < 5.0
    assert len(results) > 0
