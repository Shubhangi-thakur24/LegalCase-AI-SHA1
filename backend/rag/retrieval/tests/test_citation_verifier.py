from backend.rag.retrieval.citation_verifier import CitationVerifier


def _result(index, text="some text"):
    return {"text": text, "document_id": f"doc{index}"}


def test_cited_source_indices_order_and_dedup():
    answer = "The clause applies [S2] and also [S1] but not [S2] again."
    assert CitationVerifier.cited_source_indices(answer) == [2, 1]


def test_cited_source_indices_ignores_invalid_and_empty():
    assert CitationVerifier.cited_source_indices("no refs here") == []
    assert CitationVerifier.cited_source_indices("[S0]") == []
    assert CitationVerifier.cited_source_indices("") == []


def test_verify_returns_only_cited_results():
    results = [
        _result(1, "alpha"),
        _result(2, "beta"),
        _result(3, "gamma"),
    ]
    out = CitationVerifier.verify("See [S1] and [S3].", results)
    assert [item["source_ref"] for item in out] == ["S1", "S3"]
    assert [item["text"] for item in out] == ["alpha", "gamma"]


def test_verify_ignores_out_of_range_reference():
    results = [_result(1, "alpha")]
    assert CitationVerifier.verify("See [S5].", results) == []


def test_verify_ignores_empty_text_source():
    results = [_result(1, "alpha"), _result(2, "")]
    out = CitationVerifier.verify("See [S1] and [S2].", results)
    assert [item["source_ref"] for item in out] == ["S1"]


def test_verify_empty_answer_returns_none():
    assert CitationVerifier.verify("", [_result(1, "alpha")]) == []
