from backend.document_intelligence.quality_assessor import QualityAssessor


def test_quality_assessor_empty():
    assessor = QualityAssessor()
    result = assessor.assess("")
    assert result.is_acceptable is False
    assert result.status == "empty"
    assert result.metrics == {"character_count": 0}


def test_quality_assessor_good():
    assessor = QualityAssessor()
    text = "This is a legal document with sufficient content for processing and analysis."
    result = assessor.assess(text)
    assert result.is_acceptable is True
    assert result.status == "readable"
    assert result.metrics["character_count"] == len(text)


def test_quality_assessor_reports_observed_ocr_confidence_without_composite_score():
    result = QualityAssessor().assess("Readable legal text." * 5, ocr_confidence=62.5)
    assert result.is_acceptable is False
    assert result.status == "review_required"
    assert result.metrics["ocr_word_confidence"] == 62.5
    assert not hasattr(result, "score")
