"""Response completeness evaluator measuring legal facet coverage."""

from __future__ import annotations

import re
from typing import Any, List
from backend.evaluation.schemas import EvaluationTestCase, MetricResult


def _is_facet_covered(facet: str, text: str) -> bool:
    facet_clean = facet.strip().lower()
    text_clean = text.lower()
    if facet_clean in text_clean:
        return True

    words = [w for w in re.findall(r"\w+", facet_clean) if len(w) > 3]
    if not words:
        return False
    present = [w for w in words if w in text_clean]
    return (len(present) / len(words)) >= 0.50


class ResponseCompletenessEvaluator:
    """Evaluates whether all essential legal facets (merits, forum, limitation, remedy) are answered."""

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

        # Handling for Ambiguous Queries:
        # For ambiguous queries, completeness requires covering conditional options or clarifying missing parameters
        if ref.is_ambiguous:
            facets_to_check = ref.clarification_facets or ref.required_facets
            matched_ambiguous = []
            for facet in facets_to_check:
                if _is_facet_covered(facet, generated_answer):
                    matched_ambiguous.append(facet)
                else:
                    diagnostics.append(f"Ambiguous query response failed to address clarification/conditional facet: '{facet}'")

            coverage = len(matched_ambiguous) / len(facets_to_check) if facets_to_check else 1.0
            score = round(coverage, 4)
            passed = score >= cls.THRESHOLD

            return MetricResult(
                name="response_completeness",
                score=score,
                passed=passed,
                threshold=cls.THRESHOLD,
                details={
                    "is_ambiguous": True,
                    "clarification_facets_matched": matched_ambiguous,
                    "clarification_facets_total": facets_to_check,
                    "coverage": round(coverage, 3),
                },
                diagnostics=diagnostics,
            )

        # Handling for Unsupported Queries:
        if ref.is_unsupported:
            markers = ref.expected_unsupported_markers or ["insufficient", "not found", "record does not contain"]
            ans_lower = generated_answer.lower()
            refusal_complete = any(m.lower() in ans_lower for m in markers)
            score = 1.0 if refusal_complete else 0.3
            if not refusal_complete:
                diagnostics.append("Unsupported question did not receive a complete and explicit evidence disclaimer.")
            return MetricResult(
                name="response_completeness",
                score=score,
                passed=refusal_complete,
                threshold=cls.THRESHOLD,
                details={"unsupported_disclaimer_complete": refusal_complete},
                diagnostics=diagnostics,
            )

        # General legal query: Check required facets (substantive law, forum, remedy, precedent, etc.)
        required = ref.required_facets
        if not required:
            # Fall back to mandatory facts
            required = ref.mandatory_facts

        matched_facets = []
        missing_facets = []
        for facet in required:
            if _is_facet_covered(facet, generated_answer):
                matched_facets.append(facet)
            else:
                missing_facets.append(facet)
                diagnostics.append(f"Incomplete legal response: missing essential facet '{facet}'")

        coverage = len(matched_facets) / len(required) if required else 1.0
        score = round(coverage, 4)
        passed = score >= cls.THRESHOLD

        return MetricResult(
            name="response_completeness",
            score=score,
            passed=passed,
            threshold=cls.THRESHOLD,
            details={
                "required_facets_count": len(required),
                "matched_facets_count": len(matched_facets),
                "matched_facets": matched_facets,
                "missing_facets": missing_facets,
                "coverage": round(coverage, 3),
            },
            diagnostics=diagnostics,
        )
