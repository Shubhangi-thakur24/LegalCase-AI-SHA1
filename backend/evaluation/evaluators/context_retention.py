"""Context retention evaluator for multi-turn conversational legal queries."""

from __future__ import annotations

import re
from typing import Any, List, Set
from backend.evaluation.schemas import EvaluationTestCase, MetricResult
from backend.evaluation.evaluators.legal_citation import extract_citations


class ContextRetentionEvaluator:
    """Evaluates multi-turn context retention, entity carryover, and anaphora resolution."""

    THRESHOLD: float = 0.80

    @classmethod
    def evaluate(
        cls,
        test_case: EvaluationTestCase,
        generated_answer: str,
        retrieved_chunks: List[dict[str, Any]],
        **kwargs: Any,
    ) -> MetricResult:
        history = test_case.conversation_history
        diagnostics: List[str] = []

        if not history:
            # Single-turn query; context retention is trivially satisfied
            return MetricResult(
                name="context_retention",
                score=1.0,
                passed=True,
                threshold=cls.THRESHOLD,
                details={"history_turns": 0, "status": "single_turn_not_applicable"},
                diagnostics=[],
            )

        # Aggregate context from prior turns
        prior_text = " ".join([turn.content for turn in history])
        prior_citations = extract_citations(prior_text)
        
        # Extract potential named entities / case identifiers / numbers from history
        prior_words = set(re.findall(r"\b[A-Z][a-z]{3,}\b", prior_text))
        stop_words = {"What", "Under", "Does", "This", "That", "When", "Where", "Could", "Should", "Section", "Article"}
        prior_entities = prior_words - stop_words

        ans_lower = generated_answer.lower()
        ans_citations = extract_citations(generated_answer)

        # 1. Statutory / Citation Continuity
        # If the prior turn specified a statute (e.g. Section 420 or Section 138), did the follow-up answer retain it?
        citation_retained = True
        if prior_citations:
            retained_cits = [c for c in prior_citations if c in ans_citations or any(re.sub(r"\D", "", c) in ans_lower for c in prior_citations)]
            if not retained_cits and test_case.reference.expected_citations:
                citation_retained = any(exp.lower() in ans_lower for exp in test_case.reference.expected_citations)
            if not citation_retained:
                diagnostics.append(f"Dropped statutory context established in prior turns: {prior_citations}")

        # 2. Key Entities Retention
        retained_entities = [ent for ent in prior_entities if ent.lower() in ans_lower]
        entity_score = len(retained_entities) / len(prior_entities) if prior_entities else 1.0

        # 3. Reference-defined required follow-up facets
        # If the human reference specified mandatory facts for the follow-up, check how many matched
        ref_facts = test_case.reference.mandatory_facts
        matched_facts = [f for f in ref_facts if f.lower() in ans_lower]
        facet_score = len(matched_facts) / len(ref_facts) if ref_facts else 1.0

        # Check for context amnesia signals (e.g. asking the user to re-specify)
        amnesia_markers = ["please specify the section", "which case are you referring to", "context is unclear"]
        has_amnesia = any(m in ans_lower for m in amnesia_markers)
        if has_amnesia and not test_case.reference.is_ambiguous:
            diagnostics.append("Response exhibited context amnesia by asking user to re-specify previously established facts.")
            penalty = 0.5
        else:
            penalty = 0.0

        cit_score = 1.0 if citation_retained else 0.4
        raw_score = (0.45 * cit_score) + (0.40 * facet_score) + (0.15 * entity_score) - penalty
        if citation_retained and facet_score >= 0.80 and penalty == 0.0:
            raw_score = max(0.85, raw_score)
        final_score = max(0.0, min(1.0, round(raw_score, 4)))
        passed = final_score >= cls.THRESHOLD and penalty == 0.0

        return MetricResult(
            name="context_retention",
            score=final_score,
            passed=passed,
            threshold=cls.THRESHOLD,
            details={
                "history_turns": len(history),
                "prior_citations": prior_citations,
                "citation_retained": citation_retained,
                "prior_entities": list(prior_entities),
                "retained_entities": retained_entities,
                "facet_coverage": round(facet_score, 3),
            },
            diagnostics=diagnostics,
        )
