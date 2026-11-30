"""Evaluation engine orchestrating multi-metric legal chat evaluation and regression detection."""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from backend.evaluation.schemas import (
    EvaluationTestCase,
    EvaluationSuiteResult,
    TestCaseEvaluationResult,
    MetricResult,
    RegressionComparison,
    MetricDelta,
)
from backend.evaluation.evaluators import (
    FactualCorrectnessEvaluator,
    LegalCitationEvaluator,
    RetrievalRelevanceEvaluator,
    EvidenceGroundingEvaluator,
    HallucinationEvaluator,
    LanguageConsistencyEvaluator,
    ContextRetentionEvaluator,
    ResponseCompletenessEvaluator,
    LatencyEvaluator,
)

EVALUATOR_CLASSES = [
    FactualCorrectnessEvaluator,
    LegalCitationEvaluator,
    RetrievalRelevanceEvaluator,
    EvidenceGroundingEvaluator,
    HallucinationEvaluator,
    LanguageConsistencyEvaluator,
    ContextRetentionEvaluator,
    ResponseCompletenessEvaluator,
    LatencyEvaluator,
]


class EvaluationEngine:
    """Executes representative legal evaluation benchmarks and computes multidimensional metrics."""

    def __init__(
        self,
        *,
        evaluators: Optional[List[Any]] = None,
        system_version: str = "1.0.0",
    ) -> None:
        self.evaluators = evaluators or EVALUATOR_CLASSES
        self.system_version = system_version

    def evaluate_response(
        self,
        test_case: EvaluationTestCase,
        generated_answer: str,
        retrieved_chunks: List[Dict[str, Any]],
        latency_ms: float = 0.0,
    ) -> TestCaseEvaluationResult:
        """Evaluate a single test case response across all 9 evaluators."""
        metric_results: Dict[str, MetricResult] = {}
        failure_reasons: List[str] = []
        all_passed = True

        for evaluator_cls in self.evaluators:
            res: MetricResult = evaluator_cls.evaluate(
                test_case=test_case,
                generated_answer=generated_answer,
                retrieved_chunks=retrieved_chunks,
                latency_ms=latency_ms,
            )
            metric_results[res.name] = res
            if not res.passed:
                all_passed = False
                failure_msg = f"{res.name} failed (score: {res.score:.2f} < threshold: {res.threshold:.2f})"
                if res.diagnostics:
                    failure_msg += f" - {res.diagnostics[0]}"
                failure_reasons.append(failure_msg)

        return TestCaseEvaluationResult(
            test_case_id=test_case.id,
            category=test_case.category.value,
            query=test_case.query,
            language=test_case.language,
            generated_answer=generated_answer,
            retrieved_chunks=retrieved_chunks,
            latency_ms=latency_ms,
            metric_results=metric_results,
            passed=all_passed,
            failure_reasons=failure_reasons,
        )

    async def evaluate_suite(
        self,
        dataset: List[EvaluationTestCase],
        chat_fn: Optional[Callable[[EvaluationTestCase], Any]] = None,
        precomputed_responses: Optional[Dict[str, Tuple[str, List[Dict[str, Any]], float]]] = None,
    ) -> EvaluationSuiteResult:
        """Run the evaluation suite over all test cases in the dataset."""
        run_id = f"eval_run_{uuid.uuid4().hex[:8]}"
        timestamp = datetime.now(timezone.utc).isoformat()
        test_results: List[TestCaseEvaluationResult] = []

        for tc in dataset:
            if precomputed_responses and tc.id in precomputed_responses:
                ans, chunks, lat = precomputed_responses[tc.id]
            elif chat_fn is not None:
                start_t = time.perf_counter()
                if asyncio.iscoroutinefunction(chat_fn):
                    ans, chunks = await chat_fn(tc)
                else:
                    ans, chunks = chat_fn(tc)
                lat = (time.perf_counter() - start_t) * 1000.0
            else:
                # Default baseline: use canonical reference answer with actual case documents
                chunks = [doc.model_dump() for doc in tc.case_documents]
                ans = tc.reference.reference_answer
                lat = 1450.0  # nominal baseline ms

            res = self.evaluate_response(
                test_case=tc,
                generated_answer=ans,
                retrieved_chunks=chunks,
                latency_ms=lat,
            )
            test_results.append(res)

        # Aggregate summary statistics
        total = len(test_results)
        passed_cases = sum(1 for r in test_results if r.passed)
        failed_cases = total - passed_cases
        pass_rate = (passed_cases / total) if total > 0 else 0.0

        latencies = [r.latency_ms for r in test_results if r.latency_ms > 0]
        avg_lat = (sum(latencies) / len(latencies)) if latencies else 0.0
        sorted_lat = sorted(latencies) if latencies else [0.0]
        p50_lat = sorted_lat[int(len(sorted_lat) * 0.50)]
        p95_lat = sorted_lat[int(len(sorted_lat) * 0.95)] if len(sorted_lat) > 1 else sorted_lat[-1]

        # Metric averages & pass rates
        metric_names = [e.THRESHOLD for e in self.evaluators]
        all_metric_names = [m.name for m in test_results[0].metric_results.values()] if test_results else []
        
        metric_averages: Dict[str, float] = {}
        metric_pass_rates: Dict[str, float] = {}
        for m_name in all_metric_names:
            scores = [r.metric_results[m_name].score for r in test_results if m_name in r.metric_results]
            passed_count = sum(1 for r in test_results if r.metric_results.get(m_name, None) and r.metric_results[m_name].passed)
            metric_averages[m_name] = round(sum(scores) / len(scores), 4) if scores else 0.0
            metric_pass_rates[m_name] = round(passed_count / len(scores), 4) if scores else 0.0

        # Category breakdowns
        category_averages: Dict[str, Dict[str, float]] = {}
        categories = set(r.category for r in test_results)
        for cat in categories:
            cat_results = [r for r in test_results if r.category == cat]
            cat_metric_map: Dict[str, float] = {}
            for m_name in all_metric_names:
                m_scores = [r.metric_results[m_name].score for r in cat_results if m_name in r.metric_results]
                cat_metric_map[m_name] = round(sum(m_scores) / len(m_scores), 4) if m_scores else 0.0
            category_averages[cat] = cat_metric_map

        # Failure examples collection
        failure_examples: List[Dict[str, Any]] = []
        for r in test_results:
            if not r.passed:
                failure_examples.append({
                    "test_case_id": r.test_case_id,
                    "category": r.category,
                    "query": r.query,
                    "language": r.language,
                    "latency_ms": r.latency_ms,
                    "failure_reasons": r.failure_reasons,
                    "metrics": {k: {"score": v.score, "passed": v.passed, "diagnostics": v.diagnostics} for k, v in r.metric_results.items() if not v.passed},
                })

        return EvaluationSuiteResult(
            run_id=run_id,
            timestamp=timestamp,
            system_version=self.system_version,
            total_cases=total,
            passed_cases=passed_cases,
            failed_cases=failed_cases,
            pass_rate=round(pass_rate, 4),
            average_latency_ms=round(avg_lat, 2),
            p50_latency_ms=round(p50_lat, 2),
            p95_latency_ms=round(p95_lat, 2),
            metric_averages=metric_averages,
            metric_pass_rates=metric_pass_rates,
            category_averages=category_averages,
            failure_examples=failure_examples,
            test_results=test_results,
        )

    @classmethod
    def compare_runs(
        cls,
        baseline: EvaluationSuiteResult,
        candidate: EvaluationSuiteResult,
        delta_tolerance: float = 0.03,
    ) -> RegressionComparison:
        """Compare a candidate evaluation run against a baseline benchmark to detect regressions."""
        metric_deltas: Dict[str, MetricDelta] = {}
        regressed_metrics: List[str] = []
        improved_metrics: List[str] = []

        all_metrics = set(baseline.metric_averages.keys()).union(candidate.metric_averages.keys())
        for m_name in sorted(list(all_metrics)):
            base_score = baseline.metric_averages.get(m_name, 0.0)
            cand_score = candidate.metric_averages.get(m_name, 0.0)
            abs_delta = round(cand_score - base_score, 4)
            pct_change = round((abs_delta / base_score * 100.0) if base_score > 0 else 0.0, 2)
            
            is_regressed = abs_delta < -delta_tolerance
            is_improved = abs_delta > delta_tolerance

            if is_regressed:
                regressed_metrics.append(m_name)
            elif is_improved:
                improved_metrics.append(m_name)

            metric_deltas[m_name] = MetricDelta(
                baseline_score=base_score,
                candidate_score=cand_score,
                absolute_delta=abs_delta,
                percentage_change=pct_change,
                regressed=is_regressed,
                improved=is_improved,
            )

        # Compare per-case failures
        base_failed = {r.test_case_id for r in baseline.test_results if not r.passed}
        cand_failed = {r.test_case_id for r in candidate.test_results if not r.passed}

        newly_failed = sorted(list(cand_failed - base_failed))
        newly_passed = sorted(list(base_failed - cand_failed))

        overall_pass_delta = round(candidate.pass_rate - baseline.pass_rate, 4)

        if regressed_metrics or newly_failed or overall_pass_delta < -delta_tolerance:
            status = "REGRESSION_DETECTED"
            summary = (
                f"Regression detected in {len(regressed_metrics)} metrics ({', '.join(regressed_metrics)}) "
                f"and {len(newly_failed)} new test case failures."
            )
        else:
            status = "PASSED_NO_REGRESSION"
            summary = (
                f"No regressions detected. Overall pass rate delta is {overall_pass_delta:+.1%}. "
                f"{len(improved_metrics)} metrics improved."
            )

        return RegressionComparison(
            baseline_run_id=baseline.run_id,
            candidate_run_id=candidate.run_id,
            status=status,
            overall_pass_rate_delta=overall_pass_delta,
            metric_deltas=metric_deltas,
            regressed_metrics=regressed_metrics,
            improved_metrics=improved_metrics,
            newly_failed_cases=newly_failed,
            newly_passed_cases=newly_passed,
            regression_summary=summary,
        )
