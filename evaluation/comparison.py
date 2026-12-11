"""Transparent metric scoring, cross-dataset comparison, reports, and charts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from evaluation.dataset_loader import DatasetRecord

# Target beginner-friendly tutorial length band (characters) for scoring adequacy.
TARGET_MIN_CHARS = 800
TARGET_MAX_CHARS = 4000
MIN_VIABLE_CHARS = 200
MAX_DECAY_CHARS = 8000

FORMULA_DOCUMENTATION: dict[str, dict[str, str]] = {
    "dataset_completeness": {
        "formula": "100 * (0.4 * valid_json_rate + 0.3 * non_empty_prompt_rate + 0.3 * non_empty_completion_rate)",
        "limitation": "Measures structural presence of non-empty text, not answer usefulness.",
    },
    "prompt_uniqueness": {
        "formula": "100 * (1 - normalized_duplicate_prompt_rate)",
        "limitation": "Normalized matching collapses case/whitespace; near-duplicates (>=0.80 Jaccard) are tracked separately.",
    },
    "completion_uniqueness": {
        "formula": "100 * (1 - normalized_duplicate_completion_rate)",
        "limitation": "Measures surface uniqueness across completions, not conceptual diversity.",
    },
    "language_consistency": {
        "formula": "100 * (0.6 * bilingual_consistency_rate + 0.4 * clean_script_rate)",
        "limitation": "Bilingual consistency checks 5%-85% Telugu script ratio + Latin technical terms and zero U+FFFD; does not check Telugu grammar quality.",
    },
    "answer_length_adequacy": {
        "formula": (
            "Mean per-record piecewise score * 100: 1.0 in [800, 4000] chars; "
            "linear ramp 0->1 over [200, 800); linear decay 1->0.3 over (4000, 8000]; 0.2 if >8000."
        ),
        "limitation": "Length band is heuristic for beginner CS study guides; complex topics may legitimately need >4000 chars.",
    },
    "topic_coverage": {
        "formula": "100 * (0.5 * (covered_taxonomy_topics / total_taxonomy_topics) + 0.5 * normalized_shannon_entropy)",
        "limitation": "Keyword-based taxonomy applied identically to both datasets; misses concepts phrased solely with out-of-vocabulary terms.",
    },
    "metadata_availability": {
        "formula": "100 * (0.7 * records_with_extra_metadata_rate + 0.3 * min(avg_extra_metadata_fields / 3.0, 1.0))",
        "limitation": "Reflects dataset schema instrumentation (e.g., persona/checklist fields), NOT answer quality.",
    },
    "overall_quality_indicator": {
        "formula": (
            "0.20 * completeness + 0.15 * ((prompt_uniqueness + completion_uniqueness)/2) "
            "+ 0.20 * language_consistency + 0.15 * answer_length_adequacy "
            "+ 0.15 * (relevance_pass_rate * 100) + 0.15 * (structural_cleanliness_rate * 100)"
        ),
        "limitation": (
            "Automated composite indicator excluding metadata availability. Does NOT measure "
            "technical/factual correctness or pedagogical effectiveness."
        ),
    },
}


def _per_record_length_score(char_len: int) -> float:
    """Piecewise adequacy score in [0, 1] for beginner technical tutorial length."""
    if char_len <= 0:
        return 0.0
    if char_len < MIN_VIABLE_CHARS:
        return 0.1 * (char_len / MIN_VIABLE_CHARS)
    if char_len < TARGET_MIN_CHARS:
        return 0.1 + 0.9 * (
            (char_len - MIN_VIABLE_CHARS) / (TARGET_MIN_CHARS - MIN_VIABLE_CHARS)
        )
    if char_len <= TARGET_MAX_CHARS:
        return 1.0
    if char_len <= MAX_DECAY_CHARS:
        return 1.0 - 0.7 * (
            (char_len - TARGET_MAX_CHARS) / (MAX_DECAY_CHARS - TARGET_MAX_CHARS)
        )
    return 0.2


def compute_evaluation_scores(
    report: dict[str, Any], records: list[DatasetRecord]
) -> dict[str, float]:
    """Compute the 8 transparent 0-100 evaluation scores for one dataset."""
    rc = report["statistics"]["record_counts"]
    topic = report["statistics"]["topic_distribution"]
    meta = report["statistics"]["metadata_analysis"]
    lang = report["language_analysis"]
    dup = report["duplicate_analysis"]
    qual = report["quality_checks"]

    completeness = 100.0 * (
        0.4 * rc["valid_json_rate"]
        + 0.3 * rc["non_empty_prompt_rate"]
        + 0.3 * rc["non_empty_completion_rate"]
    )

    prompt_uniqueness = 100.0 * (1.0 - dup["prompts"]["normalized_duplicate_rate"])
    completion_uniqueness = 100.0 * (
        1.0 - dup["completions"]["normalized_duplicate_rate"]
    )

    language_consistency = 100.0 * (
        0.6 * lang["bilingual_consistency_rate"]
        + 0.4 * lang["unintended_content_and_encoding"]["clean_script_rate"]
    )

    if records:
        length_adequacy = 100.0 * (
            sum(_per_record_length_score(len(r.completion)) for r in records)
            / len(records)
        )
    else:
        length_adequacy = 0.0

    total_tax = topic["taxonomy_topic_count"] or 1
    topic_coverage = 100.0 * (
        0.5 * (topic["covered_taxonomy_topics"] / total_tax)
        + 0.5 * topic["normalized_topic_entropy"]
    )

    metadata_availability = 100.0 * (
        0.7 * meta["records_with_extra_metadata_rate"]
        + 0.3 * min(meta["avg_extra_metadata_fields"] / 3.0, 1.0)
    )

    uniqueness_avg = 0.5 * (prompt_uniqueness + completion_uniqueness)
    relevance_pct = qual["prompt_completion_relevance"]["relevance_pass_rate"] * 100.0
    structural_pct = (
        qual["completeness_and_structure"]["structural_cleanliness_rate"] * 100.0
    )

    overall_quality = (
        0.20 * completeness
        + 0.15 * uniqueness_avg
        + 0.20 * language_consistency
        + 0.15 * length_adequacy
        + 0.15 * relevance_pct
        + 0.15 * structural_pct
    )

    return {
        "dataset_completeness": round(completeness, 2),
        "prompt_uniqueness": round(prompt_uniqueness, 2),
        "completion_uniqueness": round(completion_uniqueness, 2),
        "language_consistency": round(language_consistency, 2),
        "answer_length_adequacy": round(length_adequacy, 2),
        "topic_coverage": round(topic_coverage, 2),
        "metadata_availability": round(metadata_availability, 2),
        "overall_quality_indicator": round(overall_quality, 2),
    }


def _build_comparison_rows(
    orig: dict[str, Any], impr: dict[str, Any]
) -> list[dict[str, Any]]:
    """Build structured side-by-side comparison rows for CSV/JSON/Markdown."""
    o_rc = orig["statistics"]["record_counts"]
    i_rc = impr["statistics"]["record_counts"]
    o_len = orig["statistics"]["length_statistics"]
    i_len = impr["statistics"]["length_statistics"]
    o_lang = orig["language_analysis"]
    i_lang = impr["language_analysis"]
    o_dup = orig["duplicate_analysis"]
    i_dup = impr["duplicate_analysis"]
    o_qual = orig["quality_checks"]
    i_qual = impr["quality_checks"]
    o_top = orig["statistics"]["topic_distribution"]
    i_top = impr["statistics"]["topic_distribution"]
    o_meta = orig["statistics"]["metadata_analysis"]
    i_meta = impr["statistics"]["metadata_analysis"]
    o_sc = orig["evaluation_scores"]
    i_sc = impr["evaluation_scores"]

    rows: list[tuple[str, str, float | int, float | int, str]] = [
        # 8 Core Evaluation Dimensions (0-100)
        ("Evaluation Score (0-100)", "1. Dataset Completeness", o_sc["dataset_completeness"], i_sc["dataset_completeness"], "score"),
        ("Evaluation Score (0-100)", "2. Prompt Uniqueness", o_sc["prompt_uniqueness"], i_sc["prompt_uniqueness"], "score"),
        ("Evaluation Score (0-100)", "3. Completion Uniqueness", o_sc["completion_uniqueness"], i_sc["completion_uniqueness"], "score"),
        ("Evaluation Score (0-100)", "4. Language Consistency", o_sc["language_consistency"], i_sc["language_consistency"], "score"),
        ("Evaluation Score (0-100)", "5. Answer Length Adequacy", o_sc["answer_length_adequacy"], i_sc["answer_length_adequacy"], "score"),
        ("Evaluation Score (0-100)", "6. Topic Coverage", o_sc["topic_coverage"], i_sc["topic_coverage"], "score"),
        ("Evaluation Score (0-100)", "7. Metadata Availability", o_sc["metadata_availability"], i_sc["metadata_availability"], "score"),
        ("Evaluation Score (0-100)", "8. Overall Automated Quality Indicator", o_sc["overall_quality_indicator"], i_sc["overall_quality_indicator"], "score"),
        # Record & Duplicate Inspection
        ("Dataset Inspection", "Total JSONL Lines", o_rc["total_lines"], i_rc["total_lines"], "count"),
        ("Dataset Inspection", "Valid JSON Records", o_rc["valid_json_records"], i_rc["valid_json_records"], "count"),
        ("Dataset Inspection", "Invalid JSON Records", o_rc["invalid_json_records"], i_rc["invalid_json_records"], "count"),
        ("Dataset Inspection", "Missing/Empty Prompts", o_rc["missing_or_empty_prompts"], i_rc["missing_or_empty_prompts"], "count"),
        ("Dataset Inspection", "Missing/Empty Completions", o_rc["missing_or_empty_completions"], i_rc["missing_or_empty_completions"], "count"),
        ("Dataset Inspection", "Exact Duplicate Prompts", o_dup["prompts"]["exact_duplicate_count"], i_dup["prompts"]["exact_duplicate_count"], "count"),
        ("Dataset Inspection", "Duplicate Completion Rate (%)", round(o_dup["completions"]["exact_duplicate_rate"] * 100, 2), round(i_dup["completions"]["exact_duplicate_rate"] * 100, 2), "%"),
        # Length Statistics
        ("Length Statistics", "Avg Prompt Length (chars)", o_len["prompt_chars"]["mean"], i_len["prompt_chars"]["mean"], "chars"),
        ("Length Statistics", "Avg Completion Length (chars)", o_len["completion_chars"]["mean"], i_len["completion_chars"]["mean"], "chars"),
        ("Length Statistics", "Min Completion Length (chars)", o_len["completion_chars"]["min"], i_len["completion_chars"]["min"], "chars"),
        ("Length Statistics", "Max Completion Length (chars)", o_len["completion_chars"]["max"], i_len["completion_chars"]["max"], "chars"),
        # Language & Script Analysis
        ("Language Analysis", "Completion Telugu Char Share (%)", o_lang["completion_char_share"]["telugu_pct"], i_lang["completion_char_share"]["telugu_pct"], "%"),
        ("Language Analysis", "Completion English/Latin Char Share (%)", o_lang["completion_char_share"]["english_latin_pct"], i_lang["completion_char_share"]["english_latin_pct"], "%"),
        ("Language Analysis", "Bilingual Consistency Rate (%)", round(o_lang["bilingual_consistency_rate"] * 100, 2), round(i_lang["bilingual_consistency_rate"] * 100, 2), "%"),
        ("Language Analysis", "Unintended Script or U+FFFD Records", o_lang["unintended_content_and_encoding"]["any_defect_records"], i_lang["unintended_content_and_encoding"]["any_defect_records"], "count"),
        # Quality Checks
        ("Quality Checks", "Incomplete Answer Records", o_qual["completeness_and_structure"]["incomplete_answer_records"], i_qual["completeness_and_structure"]["incomplete_answer_records"], "count"),
        ("Quality Checks", "Repetitive Content Records", o_qual["completeness_and_structure"]["repetitive_content_records"], i_qual["completeness_and_structure"]["repetitive_content_records"], "count"),
        ("Quality Checks", "Mean Prompt-Completion Lexical Recall", o_qual["prompt_completion_relevance"]["mean_lexical_recall"], i_qual["prompt_completion_relevance"]["mean_lexical_recall"], "ratio"),
        ("Quality Checks", "Relevance Pass Rate (>=0.20 recall, %)", round(o_qual["prompt_completion_relevance"]["relevance_pass_rate"] * 100, 2), round(i_qual["prompt_completion_relevance"]["relevance_pass_rate"] * 100, 2), "%"),
        ("Quality Checks", "Excessively Lengthy (>4500 chars, %)", round(o_qual["length_and_verbosity"]["excessively_lengthy_rate"] * 100, 2), round(i_qual["length_and_verbosity"]["excessively_lengthy_rate"] * 100, 2), "%"),
        ("Quality Checks", "Records With Fenced Code (%)", round(o_qual["code_snippets_and_formatting"]["fenced_code_presence_rate"] * 100, 2), round(i_qual["code_snippets_and_formatting"]["fenced_code_presence_rate"] * 100, 2), "%"),
        ("Quality Checks", "Code Format Clean Rate (among fenced, %)", round(o_qual["code_snippets_and_formatting"]["code_format_clean_among_fenced_rate"] * 100, 2), round(i_qual["code_snippets_and_formatting"]["code_format_clean_among_fenced_rate"] * 100, 2), "%"),
        # Topics & Metadata
        ("Topics & Metadata", "Covered CS Taxonomy Topics", o_top["covered_taxonomy_topics"], i_top["covered_taxonomy_topics"], "count"),
        ("Topics & Metadata", "Avg Extra Metadata Fields / Record", o_meta["avg_extra_metadata_fields"], i_meta["avg_extra_metadata_fields"], "count"),
    ]

    formatted: list[dict[str, Any]] = []
    for cat, metric, o_val, i_val, unit in rows:
        delta = round(float(i_val) - float(o_val), 4)
        formatted.append(
            {
                "category": cat,
                "metric": metric,
                "original": o_val,
                "improved": i_val,
                "delta_improved_minus_original": delta,
                "unit": unit,
            }
        )
    return formatted


def generate_comparison_chart(
    orig: dict[str, Any], impr: dict[str, Any], output_png: Path
) -> None:
    """Create a 4-panel visual comparison PNG using matplotlib."""
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#cccccc"})
    fig, axes = plt.subplots(2, 2, figsize=(15, 10), dpi=150)
    fig.patch.set_facecolor("white")

    orig_color = "#4C78A8"
    impr_color = "#F58518"

    # Panel 1: 8 Evaluation Dimensions (0-100)
    ax1 = axes[0, 0]
    dim_keys = [
        ("dataset_completeness", "1. Completeness"),
        ("prompt_uniqueness", "2. Prompt Uniqueness"),
        ("completion_uniqueness", "3. Completion Uniqueness"),
        ("language_consistency", "4. Language Consistency"),
        ("answer_length_adequacy", "5. Length Adequacy"),
        ("topic_coverage", "6. Topic Coverage"),
        ("metadata_availability", "7. Metadata Availability"),
        ("overall_quality_indicator", "8. Overall Auto Quality"),
    ]
    labels_1 = [lbl for _, lbl in dim_keys][::-1]
    o_vals_1 = [orig["evaluation_scores"][k] for k, _ in dim_keys][::-1]
    i_vals_1 = [impr["evaluation_scores"][k] for k, _ in dim_keys][::-1]
    y = np.arange(len(labels_1))
    h = 0.36
    b1 = ax1.barh(y + h / 2, o_vals_1, h, label="Original", color=orig_color)
    b2 = ax1.barh(y - h / 2, i_vals_1, h, label="Improved", color=impr_color)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels_1)
    ax1.set_xlim(0, 114)
    ax1.set_xlabel("Score (0–100)")
    ax1.set_title("8 Evaluation Dimensions (Automated Metrics)", fontweight="bold", pad=22)
    ax1.grid(axis="x", linestyle="--", alpha=0.4)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=True)
    for bar in b1:
        w = bar.get_width()
        ax1.text(w + 1.2, bar.get_y() + bar.get_height() / 2, f"{w:.1f}", va="center", fontsize=7.5)
    for bar in b2:
        w = bar.get_width()
        ax1.text(w + 1.2, bar.get_y() + bar.get_height() / 2, f"{w:.1f}", va="center", fontsize=7.5)

    # Panel 2: Completion Length Distribution Buckets
    ax2 = axes[0, 1]
    bucket_order = [
        "1-499 (very short)",
        "500-1499 (concise)",
        "1500-2999 (moderate)",
        "3000-4499 (detailed)",
        "4500-5999 (long)",
        "6000+ (excessively long)",
    ]
    short_labels = ["<500", "500–1.5k", "1.5k–3k", "3k–4.5k", "4.5k–6k", "6k+"]
    o_b = [orig["statistics"]["length_statistics"]["completion_length_buckets"].get(b, 0) for b in bucket_order]
    i_b = [impr["statistics"]["length_statistics"]["completion_length_buckets"].get(b, 0) for b in bucket_order]
    x2 = np.arange(len(short_labels))
    w2 = 0.38
    r1 = ax2.bar(x2 - w2 / 2, o_b, w2, label="Original", color=orig_color)
    r2 = ax2.bar(x2 + w2 / 2, i_b, w2, label="Improved", color=impr_color)
    ax2.set_xticks(x2)
    ax2.set_xticklabels(short_labels)
    ax2.set_ylabel("Number of Records")
    ax2.set_title("Completion Length Distribution (Characters)", fontweight="bold")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend()
    for bar in r1:
        ht = bar.get_height()
        if ht > 0:
            ax2.text(bar.get_x() + bar.get_width() / 2, ht + 8, str(int(ht)), ha="center", fontsize=7.5)
    for bar in r2:
        ht = bar.get_height()
        if ht > 0:
            ax2.text(bar.get_x() + bar.get_width() / 2, ht + 8, str(int(ht)), ha="center", fontsize=7.5)

    # Panel 3: Primary Topic Coverage
    ax3 = axes[1, 0]
    o_topics = orig["statistics"]["topic_distribution"]["primary_topic_counts"]
    i_topics = impr["statistics"]["topic_distribution"]["primary_topic_counts"]
    all_topics = sorted(
        set(o_topics) | set(i_topics),
        key=lambda t: -(o_topics.get(t, 0) + i_topics.get(t, 0)),
    )[:10][::-1]
    y3 = np.arange(len(all_topics))
    ax3.barh(y3 + h / 2, [o_topics.get(t, 0) for t in all_topics], h, label="Original", color=orig_color)
    ax3.barh(y3 - h / 2, [i_topics.get(t, 0) for t in all_topics], h, label="Improved", color=impr_color)
    ax3.set_yticks(y3)
    ax3.set_yticklabels(all_topics, fontsize=8)
    ax3.set_xlabel("Primary Record Count")
    ax3.set_title("CS/Engineering Topic Distribution (Identical Classifier)", fontweight="bold")
    ax3.grid(axis="x", linestyle="--", alpha=0.4)
    ax3.legend(loc="lower right")

    # Panel 4: Key Automated Quality & Defect Rates (%)
    ax4 = axes[1, 1]
    q_labels = [
        "Bilingual\nConsistent",
        "Relevance\nPass",
        "Fenced Code\nPresent",
        "Excessive\nLen (>4.5k)",
        "Unintended\nScript/FFFD",
        "Code Format\nWarning",
    ]

    def _q_rates(rep: dict[str, Any]) -> list[float]:
        q = rep["quality_checks"]
        la = rep["language_analysis"]
        fenced = q["code_snippets_and_formatting"]["records_with_fenced_code"]
        clean_fenced_rate = q["code_snippets_and_formatting"]["code_format_clean_among_fenced_rate"]
        return [
            round(la["bilingual_consistency_rate"] * 100, 1),
            round(q["prompt_completion_relevance"]["relevance_pass_rate"] * 100, 1),
            round(q["code_snippets_and_formatting"]["fenced_code_presence_rate"] * 100, 1),
            round(q["length_and_verbosity"]["excessively_lengthy_rate"] * 100, 1),
            round(q["language_consistency"]["unintended_script_or_ufffd_rate"] * 100, 1),
            round((1.0 - clean_fenced_rate) * 100 if fenced else 0.0, 1),
        ]

    o_q = _q_rates(orig)
    i_q = _q_rates(impr)
    x4 = np.arange(len(q_labels))
    q1 = ax4.bar(x4 - w2 / 2, o_q, w2, label="Original", color=orig_color)
    q2 = ax4.bar(x4 + w2 / 2, i_q, w2, label="Improved", color=impr_color)
    ax4.set_xticks(x4)
    ax4.set_xticklabels(q_labels, fontsize=8)
    ax4.set_ylim(0, 114)
    ax4.set_ylabel("Percentage (%)")
    ax4.set_title("Automated Quality & Defect Indicators (%)", fontweight="bold")
    ax4.grid(axis="y", linestyle="--", alpha=0.4)
    ax4.legend()
    for bar in q1:
        ht = bar.get_height()
        ax4.text(bar.get_x() + bar.get_width() / 2, ht + 1.5, f"{ht:.1f}", ha="center", fontsize=7.2)
    for bar in q2:
        ht = bar.get_height()
        ax4.text(bar.get_x() + bar.get_width() / 2, ht + 1.5, f"{ht:.1f}", ha="center", fontsize=7.2)

    fig.suptitle(
        "TeluguTech AI — Original vs Improved Dataset Evaluation (Automated Metrics Only)",
        fontsize=13,
        fontweight="bold",
        y=0.98,
    )
    plt.tight_layout(rect=[0, 0.01, 1, 0.95])
    output_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_png, dpi=150)
    plt.close(fig)


def _build_markdown_summary(
    orig: dict[str, Any],
    impr: dict[str, Any],
    comparison_rows: list[dict[str, Any]],
) -> str:
    """Render a transparent Markdown evaluation summary report."""
    lines: list[str] = [
        "# TeluguTech AI — Dataset Evaluation Summary",
        "",
        "> **Important Distinction:** Automated checks measure dataset completeness, uniqueness, "
        "Unicode script cleanliness, structural completeness, lexical relevance, length distributions, "
        "and code formatting. They **do not** verify technical, mathematical, or pedagogical accuracy; "
        "manual domain-expert review is required before model training.",
        "",
        "## 1. Datasets Evaluated",
        "",
        f"- **Original:** `{orig['statistics']['file_path']}` ({orig['statistics']['record_counts']['valid_json_records']} valid / {orig['statistics']['record_counts']['total_lines']} lines)",
        f"- **Improved:** `{impr['statistics']['file_path']}` ({impr['statistics']['record_counts']['valid_json_records']} valid / {impr['statistics']['record_counts']['total_lines']} lines)",
        "",
        "## 2. Side-by-Side Comparison",
        "",
        "| Category | Metric | Original | Improved | Delta (Imp - Orig) | Unit |",
        "|---|---|---:|---:|---:|---|",
    ]

    for row in comparison_rows:
        delta_str = f"{row['delta_improved_minus_original']:+g}"
        lines.append(
            f"| {row['category']} | {row['metric']} | {row['original']} | {row['improved']} | {delta_str} | {row['unit']} |"
        )

    lines.extend(
        [
            "",
            "## 3. Scoring Formulas & Limitations",
            "",
        ]
    )
    for key, doc in FORMULA_DOCUMENTATION.items():
        lines.append(f"- **{key}**: `{doc['formula']}`  ")
        lines.append(f"  *Limitation:* {doc['limitation']}")

    lines.extend(
        [
            "",
            "## 4. Issues Flagged for Manual Review",
            "",
            f"- **Original** unintended script or `U+FFFD` records: `{orig['language_analysis']['unintended_content_and_encoding']['any_defect_records']}` "
            f"(Devanagari/CJK/Cyrillic/etc. leakage or replacement chars); code formatting warnings among fenced blocks: "
            f"`{round((1 - orig['quality_checks']['code_snippets_and_formatting']['code_format_clean_among_fenced_rate']) * 100, 2)}%`; "
            f"excessively lengthy (>4500 chars): `{orig['quality_checks']['length_and_verbosity']['excessively_lengthy_records']}`.",
            f"- **Improved** unintended script or `U+FFFD` records: `{impr['language_analysis']['unintended_content_and_encoding']['any_defect_records']}`; "
            f"code formatting warnings among fenced blocks: "
            f"`{round((1 - impr['quality_checks']['code_snippets_and_formatting']['code_format_clean_among_fenced_rate']) * 100, 2)}%`; "
            f"excessively lengthy (>4500 chars): `{impr['quality_checks']['length_and_verbosity']['excessively_lengthy_records']}`.",
            "- See `results/original_report.json` and `results/improved_report.json` for line-level flagged record samples.",
            "",
            "![Dataset Comparison Chart](dataset_comparison.png)",
            "",
        ]
    )
    return "\n".join(lines)


def write_comparison_outputs(
    orig_report: dict[str, Any],
    impr_report: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    """Write JSON reports, comparison CSV/JSON, Markdown summary, and PNG chart."""
    output_dir.mkdir(parents=True, exist_ok=True)

    orig_path = output_dir / "original_report.json"
    impr_path = output_dir / "improved_report.json"
    comp_csv_path = output_dir / "dataset_comparison.csv"
    comp_json_path = output_dir / "dataset_comparison.json"
    summary_md_path = output_dir / "evaluation_summary.md"
    chart_png_path = output_dir / "dataset_comparison.png"

    with orig_path.open("w", encoding="utf-8") as f:
        json.dump(orig_report, f, indent=2, ensure_ascii=False)

    with impr_path.open("w", encoding="utf-8") as f:
        json.dump(impr_report, f, indent=2, ensure_ascii=False)

    comparison_rows = _build_comparison_rows(orig_report, impr_report)
    df = pd.DataFrame(comparison_rows)
    df.to_csv(comp_csv_path, index=False, encoding="utf-8")

    comparison_payload = {
        "disclaimer": (
            "Automated metrics only; technical and pedagogical accuracy require manual verification."
        ),
        "formula_documentation": FORMULA_DOCUMENTATION,
        "scores": {
            "original": orig_report["evaluation_scores"],
            "improved": impr_report["evaluation_scores"],
        },
        "comparison_table": comparison_rows,
    }
    with comp_json_path.open("w", encoding="utf-8") as f:
        json.dump(comparison_payload, f, indent=2, ensure_ascii=False)

    summary_md = _build_markdown_summary(orig_report, impr_report, comparison_rows)
    with summary_md_path.open("w", encoding="utf-8") as f:
        f.write(summary_md)

    generate_comparison_chart(orig_report, impr_report, chart_png_path)
    return comparison_payload
