from backend.legal_research.query_analyzer import QueryAnalyzer


def test_query_analyzer_basic():
    analyzer = QueryAnalyzer()
    result = analyzer.analyze("What is the case about")
    assert "language" in result
