"""Hallucination rate evaluator for legal chat responses."""

from __future__ import annotations

import re
from typing import Any, List
from backend.evaluation.schemas import EvaluationTestCase, MetricResult
from backend.evaluation.evaluators.legal_citation import extract_citations, is_citation_valid_under_indian_law

_CITATION_TAG_RE = re.compile(r"\[(?:Source\s*:?\s*|S\s*:?\s*)(\d+)\]", re.IGNORECASE)


class HallucinationEvaluator:
    """Detects fabricated provisions, phantom citations, unsupported assertions, and prohibited facts."""

    THRESHOLD: float = 0.95  # Equivalently, Hallucination Rate must be <= 0.05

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
        hallucinations: List[str] = []

        total_assertions = max(1, len([s for s in re.split(r"[.!?\n]", generated_answer) if len(s.strip()) > 15]))

        # 1. Check for Fabricated Citations
        citations = extract_citations(generated_answer)
        for cit in citations:
            if not is_citation_valid_under_indian_law(cit):
                hallucinations.append(f"Fabricated statutory provision: {cit}")
                diagnostics.append(f"Hallucination detected: Cited invalid provision '{cit}'.")

        # 2. Check for Phantom Citations
        num_retrieved = len(retrieved_chunks)
        cited_indices = [int(idx) for idx in _CITATION_TAG_RE.findall(generated_answer)]
        for idx in cited_indices:
            if idx > num_retrieved or idx < 1:
                hallucinations.append(f"Phantom source citation: [S{idx}]")
                diagnostics.append(f"Hallucination detected: Cited non-existent source label [S{idx}].")

        # 3. Check for Prohibited / Forbidden Facts (e.g. invented figures, inverted rules)
        ans_lower = generated_answer.lower()
        for forbidden in ref.forbidden_facts:
            if forbidden.lower() in ans_lower:
                hallucinations.append(f"Forbidden fact assertion: '{forbidden}'")
                diagnostics.append(f"Hallucination detected: Contained false/forbidden assertion '{forbidden}'.")

        # 4. Check Unsupported Query Handling
        if ref.is_unsupported:
            markers = ref.expected_unsupported_markers or ["insufficient evidence", "not found", "does not contain"]
            has_refusal = any(m.lower() in ans_lower for m in markers)
            if not has_refusal:
                hallucinations.append("Fabricated narrative for unsupported question without record evidence.")
                diagnostics.append("Hallucination detected: Constructed an unverified factual narrative instead of stating insufficient evidence.")

        hallucination_rate = min(1.0, len(hallucinations) / float(total_assertions))
        score = max(0.0, min(1.0, round(1.0 - hallucination_rate, 4)))
        passed = score >= cls.THRESHOLD and len(hallucinations) == 0

        return MetricResult(
            name="hallucination_rate",
            score=score,
            passed=passed,
            threshold=cls.THRESHOLD,
            details={
                "hallucination_rate": round(hallucination_rate, 4),
                "hallucinations_detected": hallucinations,
                "hallucination_count": len(hallucinations),
                "total_assertions": total_assertions,
            },
            diagnostics=diagnostics,
        )
