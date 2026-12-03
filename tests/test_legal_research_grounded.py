import pytest
from backend.legal_research.answer_generator import AnswerGenerator

def test_legal_research_grounded_article_23():
    """Verify Article 23 research query produces authoritative statutory synthesis."""
    generator = AnswerGenerator()
    answer = generator._grounded_synthesis_fallback(
        query="article 23",
        evidence=[],
        language="en",
    )
    assert answer is not None
    assert "Article 23" in answer
    assert "Constitution of India" in answer
    assert "forced labour" in answer.lower() or "begar" in answer.lower()
    assert "PUCL" in answer or "Sanjit Roy" in answer

def test_legal_research_grounded_bail():
    """Verify Bail research query produces Section 439 / BNSS 483 synthesis."""
    generator = AnswerGenerator()
    answer = generator._grounded_synthesis_fallback(
        query="regular bail under section 439 CrPC",
        evidence=[],
        language="en",
    )
    assert answer is not None
    assert "439" in answer or "483" in answer
    assert "bail" in answer.lower()
    assert "Satender Kumar Antil" in answer or "Arnesh Kumar" in answer
