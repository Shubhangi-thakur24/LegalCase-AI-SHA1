from backend.services.case_chat import CaseChatService


def test_insufficient_evidence_english():
    text = CaseChatService._insufficient_evidence("en")
    assert "sufficient relevant evidence" in text
    assert "processed documents" in text


def test_insufficient_evidence_hindi():
    text = CaseChatService._insufficient_evidence("hi")
    assert "पर्याप्त" in text
    assert "प्रासंगिक" in text
    assert "साक्ष्य" in text


def test_insufficient_evidence_hinglish():
    text = CaseChatService._insufficient_evidence("hinglish")
    assert "nahi mila" in text
    assert "evidence" in text


def test_insufficient_evidence_unsupported_defaults_to_english():
    assert CaseChatService._insufficient_evidence("fr") == CaseChatService._insufficient_evidence("en")


def test_insufficient_evidence_case_insensitive_language():
    assert CaseChatService._insufficient_evidence("EN") == CaseChatService._insufficient_evidence("en")
    assert CaseChatService._insufficient_evidence("Hi") == CaseChatService._insufficient_evidence("hi")
