from backend.rag.retrieval.context_builder import ContextBuilder


def test_evidence_context_preserves_extraction_quality_provenance():
    blocks = ContextBuilder.build_evidence_blocks(
        [
            {
                "document_id": "doc-1",
                "chunk_id": "chunk-1",
                "page_number": 4,
                "text": "Section 302 IPC",
                "metadata": {
                    "pageQualityStatus": "low",
                    "pageExtractionMethod": "ocr",
                    "pageOcrConfidence": 42.5,
                },
            }
        ]
    )

    assert "page: 4" in blocks[0]
    assert "extraction_quality: low; method: ocr" in blocks[0]
    assert "Section 302 IPC" in blocks[0]
