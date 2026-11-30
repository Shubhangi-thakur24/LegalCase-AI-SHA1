from backend.legal_research.evidence_processor import EvidenceProcessor


def test_evidence_processor_dedup():
    processor = EvidenceProcessor()
    result = processor.process([{"chunk_id": "1", "text": "test"}, {"chunk_id": "1", "text": "test"}])
    assert len(result) == 1
