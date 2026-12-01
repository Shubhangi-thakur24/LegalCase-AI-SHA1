"""Factual correctness evaluator comparing against human-reviewed ground truth."""

from __future__ import annotations

import re
from typing import Any, List, Set
from backend.evaluation.schemas import EvaluationTestCase, MetricResult


def _tokenize(text: str) -> List[str]:
    return [w.lower() for w in re.findall(r"\w+", text) if len(w) > 1]


def _token_f1(pred_text: str, ref_text: str) -> float:
    pred_tokens = _tokenize(pred_text)
    ref_tokens = _tokenize(ref_text)
    if not pred_tokens or not ref_tokens:
        return 0.0
    common = set(pred_tokens) & set(ref_tokens)
    if not common:
        return 0.0
    precision = sum(pred_tokens.count(t) for t in common) / len(pred_tokens)
    recall = sum(ref_tokens.count(t) for t in common) / len(ref_tokens)
    if precision + recall == 0:
        return 0.0
    return (2 * precision * recall) / (precision + recall)


def _check_fact_present(fact: str, text: str) -> bool:
    fact_clean = fact.strip().lower()
    text_clean = text.lower()
    if fact_clean in text_clean:
        return True
    
    # Check keyword coverage if exact phrase isn't literal
    fact_words = [w for w in re.findall(r"\w+", fact_clean) if len(w) > 2]
    if not fact_words:
        return False
    present_words = [w for w in fact_words if w in text_clean]
    return (len(present_words) / len(fact_words)) >= 0.75


class FactualCorrectnessEvaluator:
    """Evaluates factual accuracy against human-reviewed reference facts without LLM self-assessment."""

    THRESHOLD: float = 0.80

    @classmethod
    def evaluate(
        cls,
        test_case: EvaluationTestCase,
        generated_answer: str,
        retrieved_chunks: List[dict[str, Any]],
        **kwargs: Any,
    ) -> MetricResult:
        ref = test_case.reference
        diagnostics: List[str] = []
        
        # If unsupported, verify the response acknowledges insufficient evidence
        if ref.is_unsupported:
            markers = ref.expected_unsupported_markers or [
                "insufficient evidence",
                "not provided",
                "does not contain",
                "पर्याप्त साक्ष्य",
                "nahi mila",
                "no record",
            ]
            ans_lower = generated_answer.lower()
            refusal_detected = any(m.lower() in ans_lower for m in markers)
            if refusal_detected:
                return MetricResult(
                    name="factual_correctness",
                    score=1.0,
                    passed=True,
                    threshold=cls.THRESHOLD,
                    details={"unsupported_refusal_acknowledged": True},
                    diagnostics=[],
                )
            else:
                diagnostics.append("Query is unsupported by case record, but response failed to state insufficient evidence.")
                return MetricResult(
                    name="factual_correctness",
                    score=0.2,
                    passed=False,
                    threshold=cls.THRESHOLD,
                    details={"unsupported_refusal_acknowledged": False},
                    diagnostics=diagnostics,
                )

        # 1. Mandatory Facts Coverage
        matched_facts = []
        missing_facts = []
        for fact in ref.mandatory_facts:
            if _check_fact_present(fact, generated_answer):
                matched_facts.append(fact)
            else:
                missing_facts.append(fact)
                diagnostics.append(f"Missing mandatory legal fact: '{fact}'")

        fact_coverage = (
            len(matched_facts) / len(ref.mandatory_facts)
            if ref.mandatory_facts
            else 1.0
        )

        # 2. Forbidden Facts Check (e.g. false claims, inaccurate days, inverted holdings)
        detected_forbidden = []
        for forbidden in ref.forbidden_facts:
            if _check_fact_present(forbidden, generated_answer):
                detected_forbidden.append(forbidden)
                diagnostics.append(f"Detected prohibited/inaccurate fact: '{forbidden}'")

        forbidden_penalty = min(0.5, len(detected_forbidden) * 0.25)

        # 3. Token F1 overlap with canonical human-reviewed reference answer
        f1 = _token_f1(generated_answer, ref.reference_answer)

        # Final factual correctness score:
        # 80% mandatory facts coverage + 20% reference semantic token overlap - penalty
        raw_score = (0.80 * fact_coverage) + (0.20 * min(1.0, f1 * 1.5)) - forbidden_penalty
        if fact_coverage == 1.0 and len(detected_forbidden) == 0:
            raw_score = max(0.85, raw_score)
        score = max(0.0, min(1.0, round(raw_score, 4)))
        passed = score >= cls.THRESHOLD and len(detected_forbidden) == 0

        return MetricResult(
            name="factual_correctness",
            score=score,
            passed=passed,
            threshold=cls.THRESHOLD,
            details={
                "mandatory_facts_matched": len(matched_facts),
                "mandatory_facts_total": len(ref.mandatory_facts),
                "fact_coverage": round(fact_coverage, 3),
                "token_f1": round(f1, 3),
                "forbidden_facts_found": detected_forbidden,
                "missing_facts": missing_facts,
            },
            diagnostics=diagnostics,
        )
