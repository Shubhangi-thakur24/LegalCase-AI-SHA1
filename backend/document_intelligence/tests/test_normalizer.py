from backend.document_intelligence.text_normalizer import TextNormalizer


def test_normalizer_basic():
    normalizer = TextNormalizer()
    result = normalizer.normalize("Hello   World")
    assert result == "Hello World"


def test_normalizer_empty():
    normalizer = TextNormalizer()
    result = normalizer.normalize("")
    assert result == ""
