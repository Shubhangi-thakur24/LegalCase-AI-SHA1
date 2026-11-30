"""Language consistency evaluator verifying Hindi, English, and Hinglish fidelity."""

from __future__ import annotations

import re
from typing import Any, List
from backend.evaluation.schemas import EvaluationTestCase, MetricResult

DEVANAGARI_RANGE = re.compile(r"[\u0900-\u097F]")
LATIN_RANGE = re.compile(r"[A-Za-z]")

COMMON_HINGLISH_WORDS = {
    "hai", "hain", "kya", "bhi", "me", "mein", "ko", "se", "aur", "ya", "nahi",
    "sakta", "sakte", "hoga", "karna", "diya", "kiya", "ke", "liye", "par",
    "baad", "pehle", "gaya", "gayi", "karein", "milega", "daayar"
}

COMMON_HINDI_LEGAL_TERMS = {
    "धारा", "जमानत", "न्यायालय", "उच्च न्यायालय", "सत्र", "याचिका", "साक्ष्य",
    "आरोपी", "प्रावधान", "अग्रिम", "संविधान", "पुलिस", "अधिनियम"
}


def analyze_scripts(text: str) -> dict[str, float]:
    dev_count = len(DEVANAGARI_RANGE.findall(text))
    lat_count = len(LATIN_RANGE.findall(text))
    total_letters = dev_count + lat_count
    if total_letters == 0:
        return {"devanagari_ratio": 0.0, "latin_ratio": 0.0}
    return {
        "devanagari_ratio": dev_count / total_letters,
        "latin_ratio": lat_count / total_letters,
    }


class LanguageConsistencyEvaluator:
    """Evaluates whether the response language and script matches query language expectations."""

    THRESHOLD: float = 0.85

    @classmethod
    def evaluate(
        cls,
        test_case: EvaluationTestCase,
        generated_answer: str,
        retrieved_chunks: List[dict[str, Any]],
        **kwargs: Any,
    ) -> MetricResult:
        expected_lang = (test_case.language or "en").strip().lower()
        diagnostics: List[str] = []
        script_stats = analyze_scripts(generated_answer)
        dev_ratio = script_stats["devanagari_ratio"]
        lat_ratio = script_stats["latin_ratio"]
        ans_lower = generated_answer.lower()
        words = set(re.findall(r"\w+", ans_lower))

        score = 1.0

        if expected_lang == "hi":
            # Must feature prominent Devanagari script and Hindi legal markers
            if dev_ratio < 0.20:
                score = 0.20
                diagnostics.append(f"Expected Hindi response, but Devanagari script ratio was only {dev_ratio:.1%} (fell back to English).")
            else:
                hindi_matches = [w for w in COMMON_HINDI_LEGAL_TERMS if w in generated_answer]
                if not hindi_matches and dev_ratio < 0.40:
                    score = 0.60
                    diagnostics.append("Hindi response lacked standard Hindi legal terminology.")
                else:
                    score = min(1.0, 0.60 + (dev_ratio * 0.40))

        elif expected_lang == "en":
            # Must be predominantly Latin English
            if lat_ratio < 0.85:
                score = max(0.1, lat_ratio)
                diagnostics.append(f"Expected English response, but Latin ratio was only {lat_ratio:.1%} with unexpected foreign characters.")
            else:
                score = 1.0

        elif expected_lang == "hinglish":
            # Hinglish: Can be Latin with Hindi markers or bilingual Devanagari/English
            hinglish_matches = words.intersection(COMMON_HINGLISH_WORDS)
            has_hinglish_lexicon = len(hinglish_matches) >= 2 or dev_ratio > 0.15
            if has_hinglish_lexicon:
                score = 1.0
            else:
                # If pure formal English was generated for a colloquial Hinglish query
                score = 0.80
                diagnostics.append("Hinglish query received formal English response without conversational code-mixing.")

        # Check refusal language consistency for unsupported queries
        if test_case.reference.is_unsupported:
            if expected_lang == "hi" and dev_ratio < 0.20:
                score = min(score, 0.3)
                diagnostics.append("Refusal message for Hindi query was not presented in Hindi.")
            elif expected_lang == "hinglish" and "nahi" not in ans_lower and dev_ratio < 0.10:
                score = min(score, 0.85)

        score = round(score, 4)
        passed = score >= cls.THRESHOLD

        return MetricResult(
            name="language_consistency",
            score=score,
            passed=passed,
            threshold=cls.THRESHOLD,
            details={
                "expected_language": expected_lang,
                "devanagari_ratio": round(dev_ratio, 3),
                "latin_ratio": round(lat_ratio, 3),
            },
            diagnostics=diagnostics,
        )
