"""Automated tests for LocalHeuristicClassificationPredictor."""

import pytest

from backend.agents.document_classification.taxonomy import (
    document_type_for_label,
    legal_category_for_label,
)
from backend.ml.classification.inference.local_heuristic_predictor import (
    LocalHeuristicClassificationPredictor,
)
from backend.ml.classification.src.schemas import ClassificationRequest


@pytest.fixture
def predictor():
    return LocalHeuristicClassificationPredictor()


def test_model_version_and_contract(predictor):
    """Verify model version and protocol implementation."""
    assert predictor.MODEL_VERSION == "LegalCase-heuristic-bilingual-v1"


def test_empty_input_handling(predictor):
    """Empty or whitespace text is rejected by schema, and predictor handles empty requests."""
    with pytest.raises(ValueError, match="must not be empty or whitespace"):
        ClassificationRequest(text="   ")

    # Predictor interface safety check when receiving a request with empty content
    class EmptyRequest:
        text = ""
        filename = ""
        language = None

    result = predictor.predict(EmptyRequest())  # type: ignore[arg-type]
    assert result.label == "UNKNOWN"
    assert result.confidence == 0.0
    assert result.needs_review is True
    assert result.model_version == predictor.MODEL_VERSION


def test_preprocessing_and_normalization(predictor):
    """Text with carriage returns and messy spaces should be properly normalized."""
    messy_text = "IN  THE   SUPREME  COURT\r\n\r\nDELIVERED  THE  FOLLOWING  JUDGMENT\r\nAPPEAL DISMISSED."
    req = ClassificationRequest(text=messy_text)
    result = predictor.predict(req)

    assert result.label == "JUDGMENT"
    assert result.confidence >= 0.75
    assert result.needs_review is False


def test_english_writ_petition(predictor):
    """English writ petitions under Article 226/32 should be recognized as WRIT_PETITION."""
    text = "IN THE HIGH COURT OF DELHI\nWRIT PETITION (CIVIL) NO. 102/2024\nPETITION UNDER ARTICLE 226 FOR WRIT OF MANDAMUS"
    req = ClassificationRequest(text=text, language="en")
    result = predictor.predict(req)

    assert result.label == "WRIT_PETITION"
    assert result.confidence >= 0.80
    assert result.needs_review is False


def test_english_interim_order(predictor):
    """English interim orders should be classified as ORDER."""
    text = "HIGH COURT OF BOMBAY\nINTERIM ORDER DATED 12.02.2024\nIT IS ORDERED THAT RESPONDENT MAINTAIN STATUS QUO."
    req = ClassificationRequest(text=text, language="en")
    result = predictor.predict(req)

    assert result.label == "ORDER"
    assert result.confidence >= 0.80
    assert result.needs_review is False


def test_english_bail_application(predictor):
    """English bail applications should be classified as BAIL_APPLICATION."""
    text = "IN THE COURT OF SESSIONS JUDGE\nBAIL APPLICATION NO. 45/2024\nAPPLICATION UNDER SECTION 439 CRPC FOR REGULAR BAIL"
    req = ClassificationRequest(text=text, language="en")
    result = predictor.predict(req)

    assert result.label == "BAIL_APPLICATION"
    assert result.confidence >= 0.80
    assert result.needs_review is False


def test_hindi_bail_application(predictor):
    """Hindi Devanagari bail applications should be recognized with high confidence."""
    text = "न्यायालय सत्र न्यायाधीश मेरठ। जमानत प्रार्थना पत्र अंतर्गत धारा 439 द.प्र.सं.। अभियुक्त को जमानत पर रिहा किया जाए।"
    req = ClassificationRequest(text=text, language="hi")
    result = predictor.predict(req)

    assert result.label == "BAIL_APPLICATION"
    assert result.confidence >= 0.90
    assert result.needs_review is False


def test_hindi_first_information_report(predictor):
    """Hindi FIR should be identified with high confidence."""
    text = "प्रथम सूचना रिपोर्ट (धारा 154 दं.प्र.सं.)\nथाना कोतवाली, मुकदमा अपराध संख्या: 112/2024\nप्राथमिकी दर्ज कर विवेचना की जाए।"
    req = ClassificationRequest(text=text, language="hi")
    result = predictor.predict(req)

    assert result.label == "FIRST_INFORMATION_REPORT"
    assert result.confidence >= 0.90
    assert result.needs_review is False


def test_hindi_shapat_patra_affidavit(predictor):
    """Hindi Shapat Patra should be classified as AFFIDAVIT."""
    text = "न्यायालय सिविल जज। शपथ पत्र। मैं सत्यनिष्ठापूर्वक प्रतिज्ञान करता हूँ एवं शपथपूर्वक बयान करता हूँ।"
    req = ClassificationRequest(text=text, language="hi")
    result = predictor.predict(req)

    assert result.label == "AFFIDAVIT"
    assert result.confidence >= 0.90
    assert result.needs_review is False


def test_hindi_anubandh_contract(predictor):
    """Hindi Anubandh should be classified as CONTRACT."""
    text = "अनुबंध पत्र / संविदा। प्रथम पक्ष एवं द्वितीय पक्ष के मध्य दुकान किराये पर देने हेतु यह संविदा निष्पादित की गई।"
    req = ClassificationRequest(text=text, language="hi")
    result = predictor.predict(req)

    assert result.label == "CONTRACT"
    assert result.confidence >= 0.85
    assert result.needs_review is False


def test_bilingual_order_disposing_bail(predictor):
    """A bilingual court order disposing a bail application should classify as ORDER, not petition."""
    text = "न्यायालय सत्र न्यायाधीश, दिल्ली\nORDER DATED 05.04.2024\nHeard both sides on bail application. Bail application is rejected."
    req = ClassificationRequest(text=text, language="mixed")
    result = predictor.predict(req)

    assert result.label == "ORDER"
    assert result.confidence >= 0.50
    assert result.needs_review is True


def test_bilingual_fir_with_english_sections(predictor):
    """Bilingual FIR with English sections should classify as FIRST_INFORMATION_REPORT."""
    text = "POLICE STATION SECTOR 20 NOIDA\nFIRST INFORMATION REPORT / प्राथमिकी\nCase Crime No: 412/2024\nSections: 420, 467 IPC\nवादी ने प्रार्थना पत्र दिया कि धोखाधड़ी की गई।"
    req = ClassificationRequest(text=text, language="mixed")
    result = predictor.predict(req)

    assert result.label == "FIRST_INFORMATION_REPORT"
    assert result.confidence >= 0.90


def test_filename_fallback_when_text_has_no_cues(predictor):
    """When text is generic, filename cues should provide secondary identification."""
    text = "General correspondence regarding pending administrative records in the registry."
    req = ClassificationRequest(text=text, filename="bail_petition_scan.pdf")
    result = predictor.predict(req)

    assert result.label == "BAIL_APPLICATION"
    assert result.confidence == 0.85
    assert "filename" in result.explanation.lower()


def test_generic_document_needs_review(predictor):
    """A completely generic document with no cues should be marked needs_review."""
    text = "The quick brown fox jumps over the lazy dog. Notice of standard office timings."
    req = ClassificationRequest(text=text)
    result = predictor.predict(req)

    assert result.label in ("LEGAL_DOCUMENT", "LEGAL_NOTICE")
    if result.label == "LEGAL_DOCUMENT":
        assert result.needs_review is True
        assert result.confidence <= 0.60


def test_taxonomy_label_mapping_alignment(predictor):
    """All predicted labels must map to valid canonical types in taxonomy.py."""
    sample_texts = [
        ("Delivered the following judgment. Appeal dismissed.", "en"),
        ("Interim order dated 10.01.2024. Status quo.", "en"),
        ("Writ Petition under Article 226 for writ of mandamus.", "en"),
        ("Bail Application under Section 439 CrPC.", "en"),
        ("First Information Report under Section 154.", "en"),
        ("Charge sheet submitted under Section 173 CrPC.", "en"),
        ("Affidavit. Deponent solemnly affirms.", "en"),
        ("Legal notice under Section 138 NI Act.", "en"),
        ("This Contract Agreement. In witness whereof.", "en"),
        ("Memorandum of Agreement dated 01.01.2024.", "en"),
        ("Legal opinion of counsel. We advise.", "en"),
        ("जमानत प्रार्थना पत्र अंतर्गत धारा 439।", "hi"),
        ("प्रथम सूचना रिपोर्ट। प्राथमिकी।", "hi"),
        ("शपथ पत्र। सत्यनिष्ठापूर्वक प्रतिज्ञान।", "hi"),
        ("अनुबंध पत्र। संविदा।", "hi"),
        ("सहमति पत्र। करारनामा।", "hi"),
    ]

    for text, lang in sample_texts:
        res = predictor.predict(ClassificationRequest(text=text, language=lang))
        # Verify document_type_for_label resolves to a non-None valid canonical type
        canonical_type = document_type_for_label(res.label)
        assert canonical_type is not None, f"Label {res.label} failed to map in taxonomy.py"
