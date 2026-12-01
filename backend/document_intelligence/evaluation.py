"""Evaluation utilities for document intelligence."""

from dataclasses import dataclass


@dataclass
class EvaluationMetrics:
    accuracy: float = 0.0
    precision: float = 0.0
    recall: float = 0.0
    f1_score: float = 0.0
    bleu_score: float = 0.0
    rouge_score: float = 0.0


class Evaluator:
    """Evaluate model performance."""

    def evaluate_extraction(self, predicted: str, ground_truth: str) -> EvaluationMetrics:
        # Simple evaluation
        if not ground_truth:
            return EvaluationMetrics()

        # Character/word overlap as basic metric
        pred_words = set(predicted.lower().split())
        gt_words = set(ground_truth.lower().split())

        if not gt_words:
            return EvaluationMetrics()

        overlap = len(pred_words & gt_words)
        precision = overlap / len(pred_words) if pred_words else 0
        recall = overlap / len(gt_words)
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

        return EvaluationMetrics(
            precision=round(precision, 4),
            recall=round(recall, 4),
            f1_score=round(f1, 4),
        )
