from backend.document_intelligence.classifier import LegalDocumentClassifier


def test_classifier_contract():
    classifier = LegalDocumentClassifier()
    text = "This agreement is made between party A and party B"
    result = classifier.classify(text)
    assert result in ["contract", "other"]


def test_classifier_judgment():
    classifier = LegalDocumentClassifier()
    text = "The court hereby orders and judgment is passed"
    result = classifier.classify(text)
    assert result in ["judgment", "other"]
