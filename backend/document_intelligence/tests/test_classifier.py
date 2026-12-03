from backend.document_intelligence.classifier import LegalDocumentClassifier
from backend.document_intelligence.schemas import DocumentType


def test_classifier_contract():
    classifier = LegalDocumentClassifier()
    text = "This contract agreement is entered into between party A and party B. In witness whereof..."
    result = classifier.classify(text)
    assert result == DocumentType.CONTRACT.value


def test_classifier_judgment():
    classifier = LegalDocumentClassifier()
    text = "In the Supreme Court of India. Delivered the following judgment. Appeal dismissed."
    result = classifier.classify(text)
    assert result == DocumentType.JUDGMENT.value


def test_classifier_order():
    classifier = LegalDocumentClassifier()
    text = "In the High Court of Bombay. Interim order dated 12.02.2024. Ad-interim stay granted."
    result = classifier.classify(text)
    assert result == DocumentType.ORDER.value


def test_classifier_writ():
    classifier = LegalDocumentClassifier()
    text = "In the High Court of Delhi. Writ Petition (Civil) under Article 226 for writ of mandamus."
    result = classifier.classify(text)
    assert result == DocumentType.WRIT.value


def test_classifier_affidavit():
    classifier = LegalDocumentClassifier()
    text = "Affidavit. I do hereby solemnly affirm and state on oath. Deponent."
    result = classifier.classify(text)
    assert result == DocumentType.AFFIDAVIT.value


def test_classifier_hindi_judgment():
    classifier = LegalDocumentClassifier()
    text = "न्यायालय मुख्य न्यायिक दंडाधिकारी। निर्णय एवं आदेश। अभियुक्त को दोषमुक्त किया जाता है।"
    result = classifier.classify(text)
    assert result == DocumentType.JUDGMENT.value


def test_classifier_hindi_affidavit():
    classifier = LegalDocumentClassifier()
    text = "शपथ पत्र। मैं सत्यनिष्ठापूर्वक प्रतिज्ञान करता हूँ कि समस्त कथन सत्य हैं।"
    result = classifier.classify(text)
    assert result == DocumentType.AFFIDAVIT.value


def test_classifier_hindi_notice():
    classifier = LegalDocumentClassifier()
    text = "विधिक सूचना। अपने पक्षकार के निर्देशानुसार धारा 138 एन.आई. एक्ट के तहत नोटिस।"
    result = classifier.classify(text)
    assert result == DocumentType.NOTICE.value


def test_classifier_bilingual():
    classifier = LegalDocumentClassifier()
    text = "High Court of Allahabad. रिट याचिका (Writ Petition) under Article 226 of the Constitution."
    result = classifier.classify(text)
    assert result == DocumentType.WRIT.value


def test_classifier_empty_text():
    classifier = LegalDocumentClassifier()
    assert classifier.classify("") == DocumentType.OTHER.value
    assert classifier.classify("   ") == DocumentType.OTHER.value

