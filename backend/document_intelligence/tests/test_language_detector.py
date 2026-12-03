import pytest
from backend.document_intelligence.language_detector import LanguageDetector


def test_language_detector_hindi():
    detector = LanguageDetector()
    text = "यह एक कानूनी दस्तावेज है"
    result = detector.detect(text)
    assert result == "hi"


def test_language_detector_english():
    detector = LanguageDetector()
    text = "This is a legal document"
    result = detector.detect(text)
    assert result == "en"


def test_language_detector_mixed():
    detector = LanguageDetector()
    text = "यह एक legal document है"
    result = detector.detect(text)
    assert result == "mixed"
