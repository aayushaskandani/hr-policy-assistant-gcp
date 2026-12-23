"""CLI script to evaluate retrieval, groundedness, citation accuracy, and guardrails.

Usage:
    uv run python scripts/evaluate.py
"""

from __future__ import annotations

import argparse
from pathlib import Path

from hr_rag.config import get_settings
from hr_rag.evals.runner import EvaluationRunner
from hr_rag.logging_config import configure_logging
from hr_rag.main import build_container


def main() -> None:
    parser = argparse.ArgumentParser(description="Run HR Policy RAG evaluation suite.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path("./data/eval/golden_dataset.json"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("./data/eval/results/latest.json"),
    )
    args = parser.parse_args()

    settings = get_settings()
    configure_logging(settings.log_level)
    c = build_container(settings)
    report = c.pipeline.run(force_reindex=False)
    c.cache.set_corpus_version(report.corpus_version)

    runner = EvaluationRunner(c.agent)
    summary = runner.run_dataset(args.dataset, output_path=args.output)

    print("\n=== HR Policy RAG Evaluation Summary ===")
    print(f"Total cases          : {summary.total_cases}")
    print(f"Passed cases         : {summary.passed_cases} ({summary.pass_rate * 100:.1f}%)")
    print(f"Avg keyword recall   : {summary.avg_keyword_recall * 100:.1f}%")
    print(f"Source hit rate      : {summary.source_hit_rate * 100:.1f}%")
    print(f"Avg faithfulness     : {summary.avg_faithfulness * 100:.1f}%")
    print(f"Guardrail pass rate  : {summary.guardrail_pass_rate * 100:.1f}%")
    print(f"Saved report         : {args.output}\n")

    for r in summary.results:
        status = "PASS" if r.passed else "FAIL"
        print(f"  [{status}] {r.id:<28} ({r.case_type:<12}) {r.notes}")

    if summary.pass_rate < 0.85:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
