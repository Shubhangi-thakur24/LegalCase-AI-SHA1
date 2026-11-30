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


def test_verify_legal_entities_and_provisions():
    results = [
        {
            "text": "The accused was booked under Section 138 of Negotiable Instruments Act in CC No. 102/2024 before the Magistrate Court.",
            "document_id": "doc1",
            "filename": "Complaint.pdf",
            "page_number": 2,
            "paragraph_index": 5,
        },
        {
            "text": "Supreme Court held in Arnesh Kumar v. State of Bihar that arrest should not be routine in offences punishable with up to 7 years.",
            "document_id": "doc2",
            "filename": "Precedent.pdf",
            "page_number": 4,
            "source_url": "https://sci.gov.in/judgments/2014_8_scc_273.pdf",
        },
    ]

    answer = (
        "According to the complaint filed under Section 138 [S1], the proceedings were initiated in 2024. "
        "Furthermore, under Arnesh Kumar v. State of Bihar [S2], the Supreme Court mandated Section 41A notice."
    )

    verified = CitationVerifier.verify(answer, results)
    assert len(verified) == 2
    assert verified[0]["source_ref"] == "S1"
    assert "Section 138" in verified[0].get("legal_provision", "")
    assert verified[0]["verified"] is True
    assert verified[0]["verification_status"] == "verified"

    assert verified[1]["source_ref"] == "S2"
    assert "Arnesh Kumar" in verified[1].get("case_name", "")
    assert "Supreme Court" in verified[1].get("court", "")
    assert verified[1]["source_url"] == "https://sci.gov.in/judgments/2014_8_scc_273.pdf"


def test_verify_flags_unsupported_case_claim():
    results = [
        {
            "text": "The lease agreement was signed on 15.01.2023 between landlord and tenant.",
            "document_id": "doc1",
            "filename": "Agreement.pdf",
        }
    ]
    # Claim falsely asserts a fictitious precedent not in the record
    answer = "In Fictitious Corporation v. NonExistent Ltd [S1], the court awarded damages."
    verified = CitationVerifier.verify(answer, results)
    assert len(verified) == 1
    assert verified[0]["verified"] is False
    assert verified[0]["verification_status"] == "unsupported"
    assert "not verified against retrieved records" in verified[0]["reason"]


def test_sanitize_unsupported_citations():
    answer = "Ground 1 is established [S1], but ground 2 relies on [S8] and [S99]."
    cleaned = CitationVerifier.sanitize_unsupported_citations(answer, max_source_index=2)
    assert "[S1]" in cleaned
    assert "[S8]" not in cleaned
    assert "[S99]" not in cleaned

