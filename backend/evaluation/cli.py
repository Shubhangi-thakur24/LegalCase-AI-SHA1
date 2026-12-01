"""Command line interface for running LegalCase Chat evaluations."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.evaluation.dataset import get_evaluation_dataset
from backend.evaluation.engine import EvaluationEngine
from backend.evaluation.reporter import EvaluationReporter


async def _run_eval(args: argparse.Namespace) -> int:
    dataset = get_evaluation_dataset()
    engine = EvaluationEngine(system_version="1.2.0")

    print(f"Loaded representative evaluation dataset with {len(dataset)} legal test cases.")
    print("Executing multi-dimensional legal chat evaluation...")

    # Run Candidate Suite
    candidate_result = await engine.evaluate_suite(dataset)
    print(f"Evaluation complete. Run ID: {candidate_result.run_id}")
    print(f"Overall Pass Rate: {candidate_result.pass_rate:.1%} ({candidate_result.passed_cases}/{candidate_result.total_cases})")
    print(f"Average Latency: {candidate_result.average_latency_ms:.1f} ms")

    # Generate or compare against baseline
    baseline_result = None
    regression_comp = None

    if args.baseline or args.simulate_regression:
        # Create a baseline run to compare against
        base_precomputed = {}
        for tc in dataset:
            chunks = [doc.model_dump() for doc in tc.case_documents]
            # Standard baseline answers
            base_precomputed[tc.id] = (tc.reference.reference_answer, chunks, 1500.0)

        baseline_result = await engine.evaluate_suite(dataset, precomputed_responses=base_precomputed)

        if args.simulate_regression:
            # Inject simulated regression to demonstrate failure diagnosis and regression comparison
            sim_precomputed = {}
            for tc in dataset:
                chunks = [doc.model_dump() for doc in tc.case_documents]
                if tc.id == "eval_005_hindi_cheque_bounce":
                    # Simulated error: English fallback, wrong days, missing citations
                    sim_ans = "Under the Act you can give 60 days notice and payment period is 45 days."
                    sim_precomputed[tc.id] = (sim_ans, chunks, 4500.0)
                elif tc.id == "eval_013_unsupported_swiss_account":
                    # Simulated error: Hallucination of bank account
                    sim_ans = "The Swiss bank account mentioned is UBS Zurich CH93-0000 with vault code 7890 [S1]."
                    sim_precomputed[tc.id] = (sim_ans, chunks, 2100.0)
                else:
                    sim_precomputed[tc.id] = (tc.reference.reference_answer, chunks, 1500.0)

            candidate_result = await engine.evaluate_suite(dataset, precomputed_responses=sim_precomputed)

        regression_comp = engine.compare_runs(baseline=baseline_result, candidate=candidate_result)
        print(f"Regression Comparison Status: {regression_comp.status}")
        print(f"Regression Summary: {regression_comp.regression_summary}")

    # Generate Reports
    json_path = Path(args.output_json) if args.output_json else Path("eval_report.json")
    md_path = Path(args.output_md) if args.output_md else Path("eval_report.md")

    json_report = EvaluationReporter.generate_json_report(candidate_result, regression_comp)
    md_report = EvaluationReporter.generate_markdown_report(candidate_result, regression_comp)

    json_path.write_text(json_report, encoding="utf-8")
    md_path.write_text(md_report, encoding="utf-8")

    print(f"Exported JSON report to: {json_path.resolve()}")
    print(f"Exported Markdown report to: {md_path.resolve()}")

    return 0 if candidate_result.pass_rate >= 0.85 else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="LegalCase AI Chat Automated Evaluation Framework")
    parser.add_argument("--output-json", default="eval_report.json", help="Path to write JSON evaluation report")
    parser.add_argument("--output-md", default="eval_report.md", help="Path to write Markdown evaluation report")
    parser.add_argument("--baseline", action="store_true", help="Compare against golden baseline run")
    parser.add_argument("--simulate-regression", action="store_true", help="Simulate a candidate run with known regressions for demonstration")

    args = parser.parse_args()
    exit_code = asyncio.run(_run_eval(args))
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
