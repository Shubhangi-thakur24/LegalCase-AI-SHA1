"""Comprehensive test suite for the Indian legal provision identification pipeline."""

import pytest
from backend.document_intelligence.provision_identifier import ProvisionIdentifier


@pytest.fixture
def identifier() -> ProvisionIdentifier:
    return ProvisionIdentifier()


def test_constitution_article_identification(identifier: ProvisionIdentifier):
    text = "The petitioner approaches under Article 226 of the Constitution of India seeking a writ of mandamus."
    provisions = identifier.identify(text)
    assert len(provisions) >= 1
    p = provisions[0]
    assert p["act_code"] == "CONST"
    assert p["section"] == "226"
    assert p["statute_era"] == "ACTIVE_STANDING"
    assert not p["is_historical"]
    assert "constitutional" in p["labels"]
    assert "writ_jurisdiction" in p["labels"]
    assert p["confidence"] >= 0.90
    assert p["char_start"] >= 0
    assert "Article 226" in p["evidence_snippet"]


def test_historical_ipc_mapping_and_outdated_reference(identifier: ProvisionIdentifier):
    text = "The accused was charged under Section 302 of the Indian Penal Code for alleged murder."
    provisions = identifier.identify(text)
    assert len(provisions) >= 1
    p = provisions[0]
    assert p["act_code"] == "IPC"
    assert p["section"] == "302"
    assert p["is_historical"] is True
    assert p["is_current"] is False
    assert p["statute_era"] == "HISTORICAL_REPEALED"
    assert "BNS" in (p["current_equivalent"] or "")
    assert "103(1)" in (p["current_equivalent"] or "")
    assert "Murder" in (p["offense_or_subject"] or "")
    assert "historical_legislation" in p["labels"]
    assert "homicide" in p["labels"]
    assert p["is_authoritative_valid"] is True
    assert p["confidence"] >= 0.90


def test_historical_crpc_bail_provision(identifier: ProvisionIdentifier):
    text = "This application for regular bail is filed under Section 439 CrPC before the High Court."
    provisions = identifier.identify(text)
    assert len(provisions) >= 1
    p = provisions[0]
    assert p["act_code"] == "CrPC"
    assert p["section"] == "439"
    assert p["is_historical"] is True
    assert "BNSS" in (p["current_equivalent"] or "")
    assert "483" in (p["current_equivalent"] or "")
    assert "bail" in p["labels"]
    assert "personal_liberty" in p["labels"]
    assert p["is_authoritative_valid"] is True


def test_current_2023_enacted_provisions(identifier: ProvisionIdentifier):
    text = "An FIR was registered under Section 103(1) BNS and Section 173 BNSS."
    provisions = identifier.identify(text)
    assert len(provisions) >= 2
    bns_p = [p for p in provisions if p["act_code"] == "BNS"][0]
    bnss_p = [p for p in provisions if p["act_code"] == "BNSS"][0]

    assert bns_p["is_current"] is True
    assert bns_p["is_historical"] is False
    assert bns_p["statute_era"] == "CURRENT_2023"
    assert "Section 302 IPC" in (bns_p["historical_equivalent"] or "")

    assert bnss_p["is_current"] is True
    assert bnss_p["statute_era"] == "CURRENT_2023"
    assert "Section 154 CrPC" in (bnss_p["historical_equivalent"] or "")


def test_electronic_evidence_crosswalk(identifier: ProvisionIdentifier):
    text = "An electronic record certificate was tendered under Section 65B of the Indian Evidence Act."
    provisions = identifier.identify(text)
    assert len(provisions) >= 1
    p = provisions[0]
    assert p["act_code"] == "IEA"
    assert p["section"] == "65B"
    assert "63 BSA" in (p["current_equivalent"] or "") or "Section 63 BSA" in (p["current_equivalent"] or "")
    assert "electronic_certificate" in p["labels"]


def test_cpc_order_rule_identification(identifier: ProvisionIdentifier):
    text = "Application for ad-interim injunction under Order 39 Rule 1 CPC was filed."
    provisions = identifier.identify(text)
    assert len(provisions) >= 1
    p = provisions[0]
    assert p["act_code"] == "CPC"
    assert "Order 39" in p["section"]
    assert "injunction" in p["labels"]
    assert p["provision_type"] == "civil_procedure"


def test_commercial_ni_act_identification(identifier: ProvisionIdentifier):
    text = "Complaint for cheque dishonour filed under Section 138 of the NI Act."
    provisions = identifier.identify(text)
    assert len(provisions) >= 1
    p = provisions[0]
    assert p["act_code"] == "NIA"
    assert p["section"] == "138"
    assert "cheque_dishonour" in p["labels"]
    assert p["provision_type"] == "commercial"


def test_prevention_of_unsupported_hallucinated_provisions(identifier: ProvisionIdentifier):
    # Section 999 IPC does not exist (IPC only has 511 sections)
    text_invalid = "The accused was prosecuted under Section 999 IPC and Article 600 Constitution."
    # When filter_invalid is True (default), impossible provisions are excluded
    valid_only = identifier.identify(text_invalid, filter_invalid=True)
    assert len(valid_only) == 0

    # When inspecting with filter_invalid=False, boundary checks flag them as invalid with 0.0 confidence
    all_res = identifier.identify(text_invalid, filter_invalid=False)
    for p in all_res:
        assert p["is_authoritative_valid"] is False
        assert p["confidence"] == 0.0
        assert "exceeds maximum statutory limit" in p["validation_notes"]


def test_traceable_evidence_extraction(identifier: ProvisionIdentifier):
    text = "It is submitted that Section 420 IPC applies because of fraudulent inducement."
    provisions = identifier.identify(text)
    assert len(provisions) == 1
    p = provisions[0]
    assert p["char_start"] == text.find("Section 420 IPC")
    assert p["char_end"] == p["char_start"] + len("Section 420 IPC")
    assert text[p["char_start"]:p["char_end"]] == "Section 420 IPC"
    assert "fraudulent inducement" in p["evidence_snippet"]


def test_bilingual_hindi_provision_identification(identifier: ProvisionIdentifier):
    text = "अभियुक्त के विरुद्ध धारा 302 भा.दं.सं. एवं धारा 438 दं.प्र.सं. के अधीन मामला दर्ज किया गया।"
    provisions = identifier.identify(text)
    assert len(provisions) >= 2
    acts = [p["act_code"] for p in provisions]
    assert "IPC" in acts
    assert "CrPC" in acts


def test_contextual_bare_section_inheritance(identifier: ProvisionIdentifier):
    text = "Charged under Section 302 IPC read with Section 34 and Section 120B."
    provisions = identifier.identify(text)
    assert len(provisions) >= 2
    sections = [p["section"] for p in provisions]
    assert "302" in sections
    assert "34" in sections


def test_empty_or_whitespace_text(identifier: ProvisionIdentifier):
    assert identifier.identify("") == []
    assert identifier.identify("   \n\t  ") == []
