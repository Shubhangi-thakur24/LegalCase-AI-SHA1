
import unicodedata

import pytest

from backend.documents.normalizer import normalize_text


def test_normalize_english_text():
    text = "   HIGH   COURT   JUDGMENT   "

    result = normalize_text(text)

    assert result == "HIGH COURT JUDGMENT"


def test_normalize_hindi_text():
    text = "  भारत   का   संविधान  "

    result = normalize_text(text)

    assert result == "भारत का संविधान"


def test_normalize_mixed_hindi_english_text():
    text = "  धारा   302 IPC  के अंतर्गत  "

    result = normalize_text(text)

    assert result == "धारा 302 IPC के अंतर्गत"


def test_unicode_nfc_normalization():
    # क + ् + ष is a canonically equivalent sequence
    # to the precomposed representation where applicable.
    text = "Cafe\u0301"

    result = normalize_text(text)

    assert result == unicodedata.normalize("NFC", text)
    assert result == "Café"


def test_devanagari_nukta_is_preserved():
    text = "ज़िला फ़ैसला"

    result = normalize_text(text)

    assert "ज़िला" in result
    assert "फ़ैसला" in result


def test_preserve_legal_sections_and_citations():
    text = "Section 302 IPC, Article 21, Case No. 123/2025"

    result = normalize_text(text)

    assert result == text


def test_preserve_paragraph_boundaries():
    text = "First paragraph.\n\nSecond paragraph."

    result = normalize_text(text)

    assert result == "First paragraph.\n\nSecond paragraph."


def test_reduce_excessive_blank_lines():
    text = "First paragraph.\n\n\n\nSecond paragraph."

    result = normalize_text(text)

    assert result == "First paragraph.\n\nSecond paragraph."


def test_normalize_windows_line_endings():
    text = "First line.\r\nSecond line.\r\nThird line."

    result = normalize_text(text)

    assert result == "First line.\nSecond line.\nThird line."


def test_empty_string():
    assert normalize_text("") == ""


def test_whitespace_only_input():
    assert normalize_text("   \t  \n  ") == ""


def test_normalization_is_idempotent():
    text = "  धारा   302 IPC\r\n\r\n  Judgment  "

    once = normalize_text(text)
    twice = normalize_text(once)

    assert once == twice


@pytest.mark.parametrize(
    "invalid_input",
    [None, 123, b"legal text", ["legal", "text"]],
)
def test_non_string_input_raises_type_error(invalid_input):
    with pytest.raises(TypeError, match="text must be a string"):
        normalize_text(invalid_input)
