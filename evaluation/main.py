"""CLI entry point for the TeluguTech AI dataset evaluation pipeline."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

# Support running both `python evaluation/main.py` and `python -m evaluation.main`.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from evaluation.comparison import compute_evaluation_scores, write_comparison_outputs
from evaluation.dataset_loader import discover_dataset_file, load_jsonl_dataset
from evaluation.dataset_statistics import compute_dataset_statistics
from evaluation.duplicate_analysis import analyze_duplicates
from evaluation.language_analysis import analyze_dataset_languages
from evaluation.quality_checks import run_quality_checks


def evaluate_single_dataset(file_path: Path, dataset_name: str) -> dict[str, Any]:
    """Run the full, identical evaluation pipeline on one JSONL dataset."""
    load_result = load_jsonl_dataset(file_path=file_path, dataset_name=dataset_name)
    stats = compute_dataset_statistics(load_result)
    lang = analyze_dataset_languages(load_result.records)
    dups = analyze_duplicates(load_result.records)
    quality = run_quality_checks(load_result.records)

    report: dict[str, Any] = {
        "dataset_name": dataset_name,
        "statistics": stats,
        "language_analysis": lang,
        "duplicate_analysis": dups,
        "quality_checks": quality,
    }
    report["evaluation_scores"] = compute_evaluation_scores(
        report, load_result.records
    )
    return report


def _configure_logging(verbose: bool) -> None:
    """Configure UTF-8 safe console logging."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(levelname)s | %(name)s | %(message)s",
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(
        description="TeluguTech AI — Compare original vs improved bilingual JSONL datasets."
    )
    parser.add_argument(
        "--original",
        type=Path,
        default=None,
        help="Path to original JSONL dataset (auto-discovered in datasets/original if omitted).",
    )
    parser.add_argument(
        "--improved",
        type=Path,
        default=None,
        help="Path to improved JSONL dataset (auto-discovered in datasets/improved if omitted).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "results",
        help="Directory where comparison reports and charts will be written.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run dataset discovery, identical evaluation, comparison, and artifact output."""
    args = parse_args(argv)
    _configure_logging(args.verbose)
    logger = logging.getLogger("evaluation.main")

    try:
        orig_path = (
            args.original
            if args.original is not None
            else discover_dataset_file(PROJECT_ROOT / "datasets" / "original")
        )
        impr_path = (
            args.improved
            if args.improved is not None
            else discover_dataset_file(PROJECT_ROOT / "datasets" / "improved")
        )
    except FileNotFoundError as exc:
        logger.error("Dataset discovery failed: %s", exc)
        return 1

    logger.info("Original dataset: %s", orig_path)
    logger.info("Improved dataset: %s", impr_path)

    orig_report = evaluate_single_dataset(orig_path, "original")
    impr_report = evaluate_single_dataset(impr_path, "improved")

    comparison_payload = write_comparison_outputs(
        orig_report=orig_report,
        impr_report=impr_report,
        output_dir=args.output_dir,
    )

    print("\n=== TeluguTech AI — Evaluation Scores (0–100, Automated Only) ===")
    print(f"{'Metric':<40} | {'Original':>9} | {'Improved':>9} | {'Delta':>8}")
    print("-" * 74)
    for row in comparison_payload["comparison_table"]:
        if row["category"] == "Evaluation Score (0-100)":
            print(
                f"{row['metric']:<40} | {row['original']:>9.2f} | "
                f"{row['improved']:>9.2f} | {row['delta_improved_minus_original']:>+8.2f}"
            )

    print("\nOutputs generated in:", args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
