from backend.document_intelligence.quality_assessor import QualityAssessor


def test_quality_assessor_empty():
    assessor = QualityAssessor()
    result = assessor.assess("")
    assert result.is_acceptable is False
    assert result.score == 0.0


def test_quality_assessor_good():
    assessor = QualityAssessor()
    text = "This is a legal document with sufficient content for processing and analysis."
    result = assessor.assess(text)
    assert result.is_acceptable is True
