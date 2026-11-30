from backend.legal_research.citation_builder import CitationBuilder


def test_citation_builder_does_not_promote_evidence_support_to_authority_verification():
    builder = CitationBuilder()
    evidence = [{"document_id": "doc-1", "chunk_id": "chunk-1", "text": "The court applied Section 12."}]

    citations = builder.build_citations("Section 12 applies [S1].", [{
        **evidence[0], "verified": True, "support_status": "verified", "source_ref": "S1"
    }])
    citations = builder.verify_citations(citations, evidence)

    assert len(citations) == 1
    assert citations[0]["evidence_supported"] is True
    assert citations[0]["verified"] is False
    assert citations[0]["authority_verification_status"] == "UNVERIFIED"


def test_citation_builder_never_promotes_a_reference_without_evidence():
    citations = CitationBuilder().verify_citations([{
        "document_id": "missing", "passage": "unbacked", "verified": True
    }], [])

    assert citations == []
