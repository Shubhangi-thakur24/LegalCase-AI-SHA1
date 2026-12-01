"""Report generator for LegalCase chat evaluation results and regression analysis."""

from __future__ import annotations

import json
from typing import Optional
from backend.evaluation.schemas import EvaluationSuiteResult, RegressionComparison


class EvaluationReporter:
    """Generates structured JSON and comprehensive Markdown reports for LegalCase evaluation."""

    @classmethod
    def generate_json_report(
        cls,
        suite_result: EvaluationSuiteResult,
        regression_comparison: Optional[RegressionComparison] = None,
    ) -> str:
        """Serialize suite results and optional regression comparisons to formatted JSON."""
        data = {
            "evaluation_result": suite_result.model_dump(),
            "regression_comparison": regression_comparison.model_dump() if regression_comparison else None,
        }
        return json.dumps(data, indent=2, ensure_ascii=False)

    @classmethod
    def generate_markdown_report(
        cls,
        suite_result: EvaluationSuiteResult,
        regression_comparison: Optional[RegressionComparison] = None,
    ) -> str:
        """Generate an executive and engineering-grade Markdown report."""
        lines = []

        lines.append("# LegalCase AI Chat Evaluation Benchmark Report")
        lines.append("")
        lines.append(f"**Run ID:** `{suite_result.run_id}` | **System Version:** `{suite_result.system_version}` | **Timestamp:** `{suite_result.timestamp}`")
        lines.append("")
        lines.append("> [!NOTE]")
        lines.append("> **Independent Legal Correctness Guarantee**: All factual correctness, citation accuracy, and evidence grounding metrics are evaluated deterministically against human-reviewed ground truth and Indian statutory crosswalks. No LLM self-assessment is used as a measure of legal validity.")
        lines.append("")

        # 1. Executive Summary Table
        lines.append("## 1. Executive Summary")
        lines.append("")
        lines.append("| Metric | Result | Benchmark Target | Status |")
        lines.append("| :--- | :--- | :--- | :--- |")
        pass_status = "PASS" if suite_result.pass_rate >= 0.85 else "FAIL"
        lines.append(f"| **Overall Suite Pass Rate** | **{suite_result.pass_rate:.1%}** ({suite_result.passed_cases}/{suite_result.total_cases}) | >= 85.0% | `{pass_status}` |")
        
        lat_status = "PASS" if suite_result.average_latency_ms <= 3000 else "DEGRADED"
        lines.append(f"| **Average Latency** | **{suite_result.average_latency_ms:.1f} ms** | <= 3000 ms | `{lat_status}` |")
        lines.append(f"| **P50 Latency** | **{suite_result.p50_latency_ms:.1f} ms** | <= 2500 ms | `INFO` |")
        lines.append(f"| **P95 Latency** | **{suite_result.p95_latency_ms:.1f} ms** | <= 5000 ms | `INFO` |")
        lines.append(f"| **Failed Cases** | **{suite_result.failed_cases}** | 0 | `{'PASS' if suite_result.failed_cases == 0 else 'WARNING'}` |")
        lines.append("")

        # 2. Multidimensional Metrics Table
        lines.append("## 2. Multi-Dimensional Performance Breakdown")
        lines.append("")
        lines.append("| Metric Dimension | Average Score | Pass Rate | Evaluation Threshold | Result |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")

        metric_display_names = {
            "factual_correctness": "Factual Correctness (Human Ground Truth)",
            "legal_citation_accuracy": "Legal Citation Accuracy (Statutory Crosswalk)",
            "retrieval_relevance": "Retrieval Relevance (P@K / R@K / MRR)",
            "evidence_grounding": "Evidence Grounding ([S1] Passage Containment)",
            "hallucination_rate": "Hallucination Freedom (1.0 - Hallucination Rate)",
            "language_consistency": "Language Consistency (EN / HI / Hinglish)",
            "context_retention": "Context Retention (Multi-turn Follow-ups)",
            "response_completeness": "Response Completeness (Required Legal Facets)",
            "latency": "Latency SLA Compliance (Target < 2500ms)",
        }

        thresholds = {
            "factual_correctness": 0.80,
            "legal_citation_accuracy": 0.80,
            "retrieval_relevance": 0.75,
            "evidence_grounding": 0.80,
            "hallucination_rate": 0.95,
            "language_consistency": 0.85,
            "context_retention": 0.80,
            "response_completeness": 0.80,
            "latency": 0.75,
        }

        for m_key, disp_name in metric_display_names.items():
            avg_score = suite_result.metric_averages.get(m_key, 0.0)
            pass_rt = suite_result.metric_pass_rates.get(m_key, 0.0)
            thresh = thresholds.get(m_key, 0.80)
            status = "PASS" if avg_score >= thresh and pass_rt >= 0.80 else "FAIL"
            lines.append(f"| **{disp_name}** | {avg_score:.2f} / 1.00 | {pass_rt:.1%} | >= {thresh:.2f} | `{status}` |")

        lines.append("")

        # 3. Category Breakdown Table
        lines.append("## 3. Performance by Query Archetype")
        lines.append("")
        lines.append("| Category | Cases | Factual Corr. | Citations | Grounding | Hallucination Free | Language Cons. |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")

        for cat_name, metrics in sorted(suite_result.category_averages.items()):
            cases_count = len([r for r in suite_result.test_results if r.category == cat_name])
            fc = metrics.get("factual_correctness", 0.0)
            cit = metrics.get("legal_citation_accuracy", 0.0)
            grd = metrics.get("evidence_grounding", 0.0)
            hal = metrics.get("hallucination_rate", 0.0)
            lang = metrics.get("language_consistency", 0.0)
            lines.append(f"| `{cat_name}` | {cases_count} | {fc:.2f} | {cit:.2f} | {grd:.2f} | {hal:.2f} | {lang:.2f} |")

        lines.append("")

        # 4. Failure Examples
        lines.append("## 4. Failure Examples & Diagnostics")
        lines.append("")
        if not suite_result.failure_examples:
            lines.append("> [!TIP]")
            lines.append("> No test failures were observed. All test cases satisfied the required thresholds.")
        else:
            for idx, fail in enumerate(suite_result.failure_examples, 1):
                lines.append(f"### Failure #{idx}: `{fail['test_case_id']}` ({fail['category'].upper()})")
                lines.append(f"- **Query:** \"{fail['query']}\"")
                lines.append(f"- **Language:** `{fail['language']}` | **Latency:** `{fail['latency_ms']:.1f} ms`")
                lines.append("- **Failure Reasons:**")
                for reason in fail["failure_reasons"]:
                    lines.append(f"  - ❌ {reason}")
                lines.append("- **Metric Diagnostics:**")
                for m_name, m_data in fail["metrics"].items():
                    diag_str = "; ".join(m_data["diagnostics"]) if m_data["diagnostics"] else "Score below threshold"
                    lines.append(f"  - `{m_name}`: score `{m_data['score']:.2f}` — {diag_str}")
                lines.append("")

        lines.append("")

        # 5. Regression Comparison Section
        if regression_comparison is not None:
            lines.append("## 5. Regression Comparison vs Baseline")
            lines.append("")
            lines.append(f"- **Baseline Run:** `{regression_comparison.baseline_run_id}`")
            lines.append(f"- **Candidate Run:** `{regression_comparison.candidate_run_id}`")
            lines.append(f"- **Verdict:** `{regression_comparison.status}`")
            lines.append(f"- **Summary:** {regression_comparison.regression_summary}")
            lines.append("")
            lines.append("| Metric | Baseline Score | Candidate Score | Delta | Change % | Regression Flag |")
            lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")

            for m_key, delta in sorted(regression_comparison.metric_deltas.items()):
                flag = "🔴 REGRESSION" if delta.regressed else ("🟢 IMPROVED" if delta.improved else "STABLE")
                lines.append(
                    f"| **{m_key}** | {delta.baseline_score:.3f} | {delta.candidate_score:.3f} | "
                    f"{delta.absolute_delta:+.3f} | {delta.percentage_change:+.1f}% | `{flag}` |"
                )

            lines.append("")
            if regression_comparison.newly_failed_cases:
                lines.append("### ⚠️ Newly Failed Cases (Regressions)")
                for case_id in regression_comparison.newly_failed_cases:
                    lines.append(f"- `{case_id}`")
                lines.append("")

            if regression_comparison.newly_passed_cases:
                lines.append("### ✅ Newly Passed Cases (Fixes / Improvements)")
                for case_id in regression_comparison.newly_passed_cases:
                    lines.append(f"- `{case_id}`")
                lines.append("")

        return "\n".join(lines)
