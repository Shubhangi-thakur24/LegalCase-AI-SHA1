"""Retrieval relevance evaluator for case chat context."""

from __future__ import annotations

from typing import Any, List, Set
from backend.evaluation.schemas import EvaluationTestCase, MetricResult


class RetrievalRelevanceEvaluator:
    """Evaluates Precision@K, Recall@K, Hit Rate, and MRR for retrieved evidence chunks."""

    THRESHOLD: float = 0.75

    @classmethod
    def evaluate(
        cls,
        test_case: EvaluationTestCase,
        generated_answer: str,
        retrieved_chunks: List[dict[str, Any]],
        **kwargs: Any,
    ) -> MetricResult:
        ref = test_case.reference
        expected_docs: Set[str] = set(ref.expected_doc_ids)
        diagnostics: List[str] = []

        if not expected_docs:
            # Query does not require specific document retrieval (e.g. general statute or unsupported query)
            return MetricResult(
                name="retrieval_relevance",
                score=1.0,
                passed=True,
                threshold=cls.THRESHOLD,
                details={"expected_doc_ids_count": 0, "status": "no_document_dependency"},
                diagnostics=[],
            )

        if not retrieved_chunks:
            diagnostics.append(f"No chunks retrieved, but expected documents: {list(expected_docs)}")
            return MetricResult(
                name="retrieval_relevance",
                score=0.0,
                passed=False,
                threshold=cls.THRESHOLD,
                details={"retrieved_count": 0, "expected_doc_ids": list(expected_docs)},
                diagnostics=diagnostics,
            )

        retrieved_doc_ids = [
            str(c.get("document_id", ""))
            for c in retrieved_chunks
            if isinstance(c, dict) and c.get("document_id")
        ]

        # Calculate metrics
        relevant_retrieved = [doc_id for doc_id in retrieved_doc_ids if doc_id in expected_docs]
        precision_at_k = len(relevant_retrieved) / len(retrieved_doc_ids) if retrieved_doc_ids else 0.0
        
        unique_relevant_retrieved = set(relevant_retrieved)
        recall_at_k = len(unique_relevant_retrieved) / len(expected_docs) if expected_docs else 1.0

        # Mean Reciprocal Rank (MRR)
        mrr = 0.0
        for rank, doc_id in enumerate(retrieved_doc_ids, 1):
            if doc_id in expected_docs:
                mrr = 1.0 / rank
                break

        hit_rate = 1.0 if unique_relevant_retrieved else 0.0

        if recall_at_k < 1.0:
            missing_docs = expected_docs - unique_relevant_retrieved
            diagnostics.append(f"Expected documents missing from retrieval: {list(missing_docs)}")

        # Combined score: 40% recall + 30% precision + 30% MRR
        combined_score = round((0.40 * recall_at_k) + (0.30 * precision_at_k) + (0.30 * mrr), 4)
        passed = combined_score >= cls.THRESHOLD and hit_rate > 0.0

        return MetricResult(
            name="retrieval_relevance",
            score=combined_score,
            passed=passed,
            threshold=cls.THRESHOLD,
            details={
                "precision_at_k": round(precision_at_k, 3),
                "recall_at_k": round(recall_at_k, 3),
                "mrr": round(mrr, 3),
                "hit_rate": hit_rate,
                "retrieved_doc_ids": retrieved_doc_ids,
                "expected_doc_ids": list(expected_docs),
                "matched_doc_ids": list(unique_relevant_retrieved),
            },
            diagnostics=diagnostics,
        )
