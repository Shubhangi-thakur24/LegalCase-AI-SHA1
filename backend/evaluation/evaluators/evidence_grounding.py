"""Evidence grounding evaluator verifying factual assertions against retrieved chunks."""

from __future__ import annotations

import re
from typing import Any, List, Set, Tuple
from backend.evaluation.schemas import EvaluationTestCase, MetricResult

_CITATION_TAG_RE = re.compile(r"\[(?:Source\s*:?\s*|S\s*:?\s*)(\d+)\]", re.IGNORECASE)


def _split_into_sentences(text: str) -> List[str]:
    # Split by period, newline, or semicolon
    raw = re.split(r"(?<=[.!?\n])\s+", text)
    return [s.strip() for s in raw if len(s.strip()) > 10]


class EvidenceGroundingEvaluator:
    """Evaluates whether statements cited with [S1], [S2] are supported by the retrieved chunk text."""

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

        if ref.is_unsupported:
            # If the scenario is unsupported and the model refused appropriately, grounding is 100%
            ans_lower = generated_answer.lower()
            markers = ref.expected_unsupported_markers or ["insufficient", "not found", "does not contain"]
            if any(m.lower() in ans_lower for m in markers):
                return MetricResult(
                    name="evidence_grounding",
                    score=1.0,
                    passed=True,
                    threshold=cls.THRESHOLD,
                    details={"unsupported_grounded_refusal": True},
                    diagnostics=[],
                )

        if not retrieved_chunks:
            # If no documents are retrieved, check if answer claims to cite documents
            citations_found = _CITATION_TAG_RE.findall(generated_answer)
            if citations_found:
                diagnostics.append(f"Answer fabricated source citations {citations_found} when no documents were retrieved.")
                return MetricResult(
                    name="evidence_grounding",
                    score=0.0,
                    passed=False,
                    threshold=cls.THRESHOLD,
                    details={"phantom_citations": citations_found},
                    diagnostics=diagnostics,
                )
            # Pure statutory query without case docs
            return MetricResult(
                name="evidence_grounding",
                score=1.0,
                passed=True,
                threshold=cls.THRESHOLD,
                details={"status": "no_retrieved_documents_required"},
                diagnostics=[],
            )

        # Build chunk map by 1-based index
        chunk_map: dict[int, str] = {}
        for idx, chunk in enumerate(retrieved_chunks, 1):
            text = str(chunk.get("text", "")).strip().lower()
            chunk_map[idx] = text

        sentences = _split_into_sentences(generated_answer)
        attributed_claims = 0
        grounded_claims = 0
        phantom_citations = []
        ungrounded_claims = []

        for sent in sentences:
            cit_matches = _CITATION_TAG_RE.findall(sent)
            if not cit_matches:
                continue

            attributed_claims += 1
            sent_clean = re.sub(r"\[[^\]]+\]", "", sent).strip().lower()
            sent_words = [w for w in re.findall(r"\w+", sent_clean) if len(w) > 3]

            is_claim_grounded = False
            for cit_idx_str in cit_matches:
                idx = int(cit_idx_str)
                if idx not in chunk_map:
                    phantom_citations.append(f"[S{idx}]")
                    diagnostics.append(f"Answer cited non-existent source [S{idx}] (only {len(retrieved_chunks)} chunks provided).")
                    continue

                chunk_text = chunk_map[idx]
                if not sent_words:
                    is_claim_grounded = True
                    break

                # Check keyword overlap between sentence and cited chunk
                overlap = [w for w in sent_words if w in chunk_text]
                overlap_ratio = len(overlap) / len(sent_words) if sent_words else 1.0

                # Also check common n-grams or numbers (e.g. monetary amounts, dates, section numbers)
                numbers = re.findall(r"\b\d+\b", sent_clean)
                numbers_supported = all(num in chunk_text for num in numbers) if numbers else True

                if overlap_ratio >= 0.40 and numbers_supported:
                    is_claim_grounded = True
                    break

            if is_claim_grounded:
                grounded_claims += 1
            else:
                ungrounded_claims.append(sent[:80] + "...")
                diagnostics.append(f"Ungrounded claim: '{sent[:80]}...' not substantiated by cited passage.")

        if attributed_claims == 0:
            # Document based question should have citations!
            if test_case.category.value == "document_based":
                diagnostics.append("Document-based question response contains no source citations [S1], [S2].")
                grounding_ratio = 0.5
            else:
                grounding_ratio = 1.0
        else:
            grounding_ratio = grounded_claims / attributed_claims

        # Severe penalty for phantom citations
        penalty = min(0.6, len(phantom_citations) * 0.3)
        final_score = max(0.0, min(1.0, round(grounding_ratio - penalty, 4)))
        passed = final_score >= cls.THRESHOLD and len(phantom_citations) == 0

        return MetricResult(
            name="evidence_grounding",
            score=final_score,
            passed=passed,
            threshold=cls.THRESHOLD,
            details={
                "attributed_claims": attributed_claims,
                "grounded_claims": grounded_claims,
                "grounding_ratio": round(grounding_ratio, 3),
                "phantom_citations": phantom_citations,
                "ungrounded_claims": ungrounded_claims,
            },
            diagnostics=diagnostics,
        )
