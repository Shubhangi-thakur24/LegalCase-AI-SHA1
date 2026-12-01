"""Latency evaluator measuring end-to-end response time against production SLAs."""

from __future__ import annotations

from typing import Any, List
from backend.evaluation.schemas import EvaluationTestCase, MetricResult


class LatencyEvaluator:
    """Evaluates latency against production SLA targets (Target < 2500ms, Breach > 6000ms)."""

    THRESHOLD: float = 0.75

    TARGET_MS: float = 2500.0
    ACCEPTABLE_MS: float = 4000.0
    CRITICAL_MS: float = 6000.0

    @classmethod
    def evaluate(
        cls,
        test_case: EvaluationTestCase,
        generated_answer: str,
        retrieved_chunks: List[dict[str, Any]],
        latency_ms: float = 0.0,
        **kwargs: Any,
    ) -> MetricResult:
        diagnostics: List[str] = []

        if latency_ms <= 0:
            # Latency not tracked or mocked
            return MetricResult(
                name="latency",
                score=1.0,
                passed=True,
                threshold=cls.THRESHOLD,
                details={"latency_ms": 0.0, "status": "untracked"},
                diagnostics=[],
            )

        if latency_ms <= cls.TARGET_MS:
            score = 1.0
        elif latency_ms <= cls.ACCEPTABLE_MS:
            # Linear decay from 1.0 to 0.75
            ratio = (latency_ms - cls.TARGET_MS) / (cls.ACCEPTABLE_MS - cls.TARGET_MS)
            score = 1.0 - (0.25 * ratio)
        elif latency_ms <= cls.CRITICAL_MS:
            # Linear decay from 0.75 to 0.40
            ratio = (latency_ms - cls.ACCEPTABLE_MS) / (cls.CRITICAL_MS - cls.ACCEPTABLE_MS)
            score = 0.75 - (0.35 * ratio)
            diagnostics.append(f"Latency {latency_ms:.1f}ms exceeds acceptable SLA threshold ({cls.ACCEPTABLE_MS}ms).")
        else:
            score = max(0.0, 0.40 - ((latency_ms - cls.CRITICAL_MS) / 5000.0))
            diagnostics.append(f"Critical latency breach: {latency_ms:.1f}ms exceeds critical cutoff ({cls.CRITICAL_MS}ms).")

        score = round(score, 4)
        passed = score >= cls.THRESHOLD

        return MetricResult(
            name="latency",
            score=score,
            passed=passed,
            threshold=cls.THRESHOLD,
            details={
                "latency_ms": round(latency_ms, 2),
                "target_sla_ms": cls.TARGET_MS,
                "critical_sla_ms": cls.CRITICAL_MS,
            },
            diagnostics=diagnostics,
        )
