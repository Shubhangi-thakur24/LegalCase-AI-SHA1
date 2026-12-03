from backend.api.legal_editor import _fallback_transform


def test_precedent_fallback_does_not_invent_or_claim_verified_authorities():
    draft = "The arrest was unlawful under Section 41."

    result = _fallback_transform(draft, "strengthen_with_precedent")

    assert "Arnesh Kumar" not in result
    assert "No precedent was added" in result


def test_factual_fallback_does_not_claim_record_cross_checks():
    result = _fallback_transform("Date 12/01/2025 under Section 35 BNSS", "audit_factual_consistency")

    assert "NOT VERIFIED" in result
    assert "did not compare the draft with case records" in result
