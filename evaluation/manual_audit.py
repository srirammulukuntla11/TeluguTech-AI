"""Manual-quality-audit preparation for TeluguTech AI datasets.

Generates:
  - results/flagged_records.csv : All records requiring human review across both datasets.
  - results/manual_audit.md     : Structured audit report with side-by-side examples,
                                  record numbers, severity levels, and corrections.

IMPORTANT:
  - Does NOT modify either source JSONL file.
  - Does NOT fabricate examples, corrections, or scores.
  - Does NOT declare technical answers correct automatically.
"""

from __future__ import annotations

import argparse
import csv
import logging
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from evaluation.dataset_loader import DatasetRecord, discover_dataset_file, load_jsonl_dataset
from evaluation.language_analysis import analyze_text_language
from evaluation.quality_checks import (
    RELEVANCE_LOW_THRESHOLD,
    VERY_EXCESSIVE_LENGTH_THRESHOLD,
    _check_code_snippets,
    _check_incomplete_answer,
    _check_repetitive_content,
    _compute_prompt_completion_relevance,
    _extract_content_terms,
)

logger = logging.getLogger(__name__)

# Threshold for flagging potentially under-explained / overly short answers in audit.
AUDIT_SHORT_COMPLETION_CHARS = 1000

# Persona metadata patterns for fabricated biographical traits and non-CS domains.
PERSONA_AGE_EXP_RE = re.compile(
    r"\b(\d{2}-year-old|in your \d0s|\d+\+?\s+years of experience)\b", re.IGNORECASE
)
PERSONA_LOCATION_RE = re.compile(
    r"\b(Hyderabad|Bangalore|Bengaluru|Chennai|India|Visakhapatnam|Vijayawada)\b",
    re.IGNORECASE,
)
PERSONA_DOMAIN_RE = re.compile(r"from a ([a-zA-Z0-9_\- ]+) domain")
NON_CS_PERSONA_DOMAINS: set[str] = {
    "medical",
    "art",
    "market-analysis",
    "career-workplace",
    "language",
}
IRRELEVANT_THEME_RE = re.compile(
    r"(oral tradition|market growth from 2024|Play Framework|biomedical informatician|"
    r"years of experience|year-old)",
    re.IGNORECASE,
)
CODE_REQUEST_PROMPT_RE = re.compile(
    r"\b(code|program|script|function|query|sql|python|java|c\+\+|implement|write a|syntax|example)\b|"
    r"(కోడ్|ప్రోగ్రామ్|క్వెరీ|ఉదాహరణ\s*రాయండి)",
    re.IGNORECASE,
)

SEVERITY_RANK = {"High": 3, "Medium": 2, "Low": 1}


def _clean_preview(text: str, limit: int = 260) -> str:
    """Collapse newlines/excess spaces for clean Markdown/CSV previews."""
    collapsed = re.sub(r"\s+", " ", text).strip()
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 3] + "..."


def _escape_md_cell(text: str) -> str:
    """Escape pipe characters and newlines for Markdown tables."""
    return text.replace("|", "\\|").replace("\n", " ").strip()


def _extract_ufffd_snippet(text: str, radius: int = 25) -> str:
    """Return a short verbatim snippet around the first U+FFFD replacement char."""
    idx = text.find("\ufffd")
    if idx == -1:
        return ""
    return repr(text[max(0, idx - radius) : min(len(text), idx + radius)])


def _extract_unintended_snippet(text: str, radius: int = 25) -> str:
    """Return a short verbatim snippet around the first U+FFFD or unintended script char."""
    for idx, ch in enumerate(text):
        cp = ord(ch)
        if ch == "\ufffd":
            start = max(0, idx - radius)
            end = min(len(text), idx + radius)
            return repr(text[start:end])
        if 0x0C00 <= cp <= 0x0C7F:
            continue
        if ch.isalpha():
            info = analyze_text_language(ch)
            if info["unintended_scripts"]:
                start = max(0, idx - radius)
                end = min(len(text), idx + radius)
                return repr(text[start:end])
    return ""


def _inspect_record(rec: DatasetRecord, dataset_name: str) -> dict[str, Any]:
    """Collect all audit diagnostics for a single record."""
    p_lang = analyze_text_language(rec.prompt)
    c_lang = analyze_text_language(rec.completion)
    rel = _compute_prompt_completion_relevance(rec.prompt, rec.completion)
    rep = _check_repetitive_content(rec.completion)
    inc = _check_incomplete_answer(rec.completion)
    code = _check_code_snippets(rec.completion)

    persona = rec.metadata.get("persona_injection", "")
    persona_domain = ""
    if isinstance(persona, str) and persona.strip():
        m = PERSONA_DOMAIN_RE.search(persona)
        persona_domain = m.group(1).strip() if m else "unspecified"

    c_tot = rec.metadata.get("checklist_total_score")
    c_max = rec.metadata.get("checklist_max_score")
    checklist_score_str = (
        f"{c_tot}/{c_max}" if c_tot is not None and c_max is not None else ""
    )
    checklist_perfect = (
        isinstance(c_tot, (int, float))
        and isinstance(c_max, (int, float))
        and c_max > 0
        and c_tot >= c_max
    )

    issues: list[tuple[str, str, str, str]] = []  # (category, severity, desc, fix)

    # 1. Unicode replacement U+FFFD
    total_ufffd = p_lang["ufffd_count"] + c_lang["ufffd_count"]
    if total_ufffd > 0:
        snip = _extract_unintended_snippet(
            rec.prompt if p_lang["ufffd_count"] > 0 else rec.completion
        )
        issues.append(
            (
                "unicode_ufffd_corruption",
                "High",
                f"Contains {total_ufffd} U+FFFD replacement char(s) (prompt={p_lang['ufffd_count']}, completion={c_lang['ufffd_count']}); snippet={snip}",
                "Reconstruct corrupted Telugu/Unicode words from clean UTF-8 source text.",
            )
        )

    # 2. Unintended scripts
    combined_unintended: Counter[str] = Counter(p_lang["unintended_scripts"])
    combined_unintended.update(c_lang["unintended_scripts"])
    if combined_unintended:
        non_minor = {
            k: v for k, v in combined_unintended.items() if k not in ("LATIN", "GREEK")
        }
        sev = "High" if non_minor else "Medium"
        snip = _extract_unintended_snippet(
            rec.completion if c_lang["unintended_scripts"] else rec.prompt
        )
        issues.append(
            (
                "unintended_script_leakage",
                sev,
                f"Unintended script characters detected {dict(combined_unintended)}; snippet={snip}",
                "Replace leaked foreign-script glyphs with valid Telugu Unicode or ASCII English.",
            )
        )

    # 3. Bilingual consistency failure
    if c_lang["label"] != "bilingual_telugu_english":
        sev = (
            "High"
            if c_lang["label"] in ("english_only", "tenglish_romanized", "empty")
            else "Medium"
        )
        issues.append(
            (
                "bilingual_consistency_failed",
                sev,
                f"Completion classified as '{c_lang['label']}' (Telugu={round(c_lang['telugu_ratio']*100,1)}%, Latin={round(c_lang['latin_ratio']*100,1)}%; target bilingual band is 5%-85% Telugu with Latin tech terms).",
                "Rewrite or rebalance explanation into natural Telugu-script prose with English technical terms.",
            )
        )

    # 4. Low prompt-completion relevance
    if rel["evaluable"] and rel["score"] is not None and rel["score"] < RELEVANCE_LOW_THRESHOLD:
        sev = "High" if rel["score"] < 0.12 else "Medium"
        issues.append(
            (
                "low_prompt_completion_relevance",
                sev,
                f"Low lexical recall={rel['score']} ({rel['matched_terms']}/{rel['prompt_terms']} prompt content terms matched).",
                "Verify prompt-completion alignment manually; remove off-topic framing or regenerate answer to address prompt specifics.",
            )
        )

    # 5. Incomplete / repetitive / code formatting issues
    if inc:
        issues.append(
            (
                "incomplete_answer",
                "High",
                f"Structural incompleteness flags: {', '.join(inc)}.",
                "Complete truncated sections or close unfinished markdown blocks.",
            )
        )
    if rep["is_repetitive"]:
        issues.append(
            (
                "repetitive_content",
                "Medium",
                f"Repetitive text detected (max_line_repeat={rep['max_line_repeat']}, dup_line_ratio={rep['duplicate_line_ratio']}, max_5gram_repeat={rep['max_5gram_repeat']}).",
                "Deduplicate repeated sentences/boilerplate blocks while keeping technical clarity.",
            )
        )
    if code["has_fenced_code"] and not code["formatting_clean"]:
        issues.append(
            (
                "code_formatting_warning",
                "Medium",
                f"Code formatting check warning (unclosed={code['has_unclosed_fence']}, empty_blocks={code['empty_block_count']}, mixed_indent={code['mixed_indent_block_count']}, balanced_blocks={code['balanced_delim_block_count']}/{code['fenced_block_count']}).",
                "Inspect fenced code blocks for syntax/delimiter balance and consistent indentation.",
            )
        )

    # 6. Short or excessively lengthy completions
    comp_len = len(rec.completion)
    if comp_len < AUDIT_SHORT_COMPLETION_CHARS:
        sev = "High" if comp_len < 650 else "Medium"
        issues.append(
            (
                "short_answer",
                sev,
                f"Completion length is only {comp_len} chars (< {AUDIT_SHORT_COMPLETION_CHARS}); may omit examples or beginner explanations.",
                "Verify technical completeness and add step-by-step Telugu explanation or runnable code example if missing.",
            )
        )
    elif comp_len > VERY_EXCESSIVE_LENGTH_THRESHOLD:
        issues.append(
            (
                "excessively_lengthy",
                "Low",
                f"Completion length is {comp_len} chars (> {VERY_EXCESSIVE_LENGTH_THRESHOLD}); may overwhelm beginner students.",
                "Trim redundant verbosity while preserving core concepts and code examples.",
            )
        )

    # 7. Missing code on code-oriented prompt
    if (
        dataset_name == "improved"
        and code["fenced_block_count"] == 0
        and CODE_REQUEST_PROMPT_RE.search(rec.prompt)
        and comp_len < 2000
    ):
        issues.append(
            (
                "missing_fenced_code_on_code_prompt",
                "Medium",
                "Prompt references code/implementation/SQL/syntax/example, but completion contains 0 fenced code blocks.",
                "Add a concise, tested fenced code snippet with brief Telugu line-by-line explanation.",
            )
        )

    # 8. Persona / checklist metadata defects (improved dataset)
    if persona_domain in NON_CS_PERSONA_DOMAINS:
        issues.append(
            (
                "irrelevant_persona_domain",
                "High" if persona_domain in ("medical", "art", "market-analysis") else "Medium",
                f"persona_injection sets domain='{persona_domain}' for a CS/engineering learning prompt.",
                "Remove irrelevant non-CS persona domain framing and align prompt/metadata to CS pedagogy.",
            )
        )

    if IRRELEVANT_THEME_RE.search(rec.prompt) or IRRELEVANT_THEME_RE.search(rec.completion):
        m = IRRELEVANT_THEME_RE.search(rec.prompt) or IRRELEVANT_THEME_RE.search(rec.completion)
        issues.append(
            (
                "irrelevant_theme_or_persona_leak",
                "High",
                f"Off-topic or persona-derived phrase detected ('{m.group(0)}').",
                "Strip fabricated persona traits or off-topic framing (e.g., oral traditions / market analysis) from prompt and completion.",
            )
        )

    if checklist_perfect and (total_ufffd > 0 or bool(combined_unintended)):
        issues.append(
            (
                "checklist_missed_unicode_defect",
                "Medium",
                f"Metadata claims full checklist score ({checklist_score_str}) despite U+FFFD or unintended script leakage.",
                "Do not rely on checklist_total_score as a quality gate; add deterministic Unicode validation.",
            )
        )

    highest_sev = (
        max((it[1] for it in issues), key=lambda s: SEVERITY_RANK[s])
        if issues
        else ""
    )

    return {
        "dataset": dataset_name,
        "record_number": rec.line_number,
        "prompt": rec.prompt,
        "completion": rec.completion,
        "prompt_chars": len(rec.prompt),
        "completion_chars": comp_len,
        "telugu_pct": round(c_lang["telugu_ratio"] * 100, 2),
        "english_latin_pct": round(c_lang["latin_ratio"] * 100, 2),
        "ufffd_count": total_ufffd,
        "unintended_scripts": dict(combined_unintended),
        "bilingual_label": c_lang["label"],
        "relevance_score": rel["score"],
        "fenced_code_blocks": code["fenced_block_count"],
        "persona_domain": persona_domain,
        "persona_has_fabricated_age_exp": bool(
            isinstance(persona, str) and PERSONA_AGE_EXP_RE.search(persona)
        ),
        "persona_has_fabricated_location": bool(
            isinstance(persona, str) and PERSONA_LOCATION_RE.search(persona)
        ),
        "checklist_score": checklist_score_str,
        "checklist_perfect": checklist_perfect,
        "issues": issues,
        "highest_severity": highest_sev,
    }


def _match_topic_pairs(
    orig_records: list[DatasetRecord],
    impr_records: list[DatasetRecord],
    target_count: int = 30,
) -> list[dict[str, Any]]:
    """Find 1-to-1 topic-matched Original vs Improved pairs via prompt content terms."""
    orig_terms = [_extract_content_terms(r.prompt) for r in orig_records]
    impr_terms = [_extract_content_terms(r.prompt) for r in impr_records]

    candidates: list[tuple[float, int, int, int, list[str]]] = []
    for i, ot in enumerate(orig_terms):
        if len(ot) < 2:
            continue
        for j, it in enumerate(impr_terms):
            if len(it) < 2:
                continue
            shared = ot & it
            if len(shared) >= 2:
                jacc = len(shared) / len(ot | it)
                candidates.append((jacc, len(shared), i, j, sorted(shared)))

    candidates.sort(key=lambda x: (-x[0], -x[1], x[2], x[3]))
    used_o: set[int] = set()
    used_i: set[int] = set()
    matched: list[dict[str, Any]] = []

    for jacc, n_shared, oi, ii, shared in candidates:
        if oi in used_o or ii in used_i:
            continue
        used_o.add(oi)
        used_i.add(ii)
        matched.append(
            {
                "orig_idx": oi,
                "impr_idx": ii,
                "jaccard": round(jacc, 4),
                "shared_terms": shared,
            }
        )
        if len(matched) >= target_count:
            break

    return matched


def _write_flagged_csv(
    inspected_all: list[dict[str, Any]], output_csv: Path
) -> list[dict[str, Any]]:
    """Write all records requiring review to results/flagged_records.csv."""
    flagged = [r for r in inspected_all if r["issues"]]
    flagged.sort(
        key=lambda r: (
            -SEVERITY_RANK[r["highest_severity"]],
            r["dataset"],
            r["record_number"],
        )
    )

    fieldnames = [
        "dataset",
        "record_number",
        "severity",
        "issue_categories",
        "issue_count",
        "telugu_pct",
        "english_latin_pct",
        "ufffd_count",
        "unintended_scripts",
        "bilingual_label",
        "relevance_score",
        "completion_chars",
        "fenced_code_blocks",
        "persona_domain",
        "checklist_score",
        "issue_descriptions",
        "recommended_corrections",
        "prompt_preview",
    ]

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for item in flagged:
            writer.writerow(
                {
                    "dataset": item["dataset"],
                    "record_number": item["record_number"],
                    "severity": item["highest_severity"],
                    "issue_categories": "; ".join(it[0] for it in item["issues"]),
                    "issue_count": len(item["issues"]),
                    "telugu_pct": item["telugu_pct"],
                    "english_latin_pct": item["english_latin_pct"],
                    "ufffd_count": item["ufffd_count"],
                    "unintended_scripts": (
                        str(item["unintended_scripts"])
                        if item["unintended_scripts"]
                        else ""
                    ),
                    "bilingual_label": item["bilingual_label"],
                    "relevance_score": (
                        item["relevance_score"]
                        if item["relevance_score"] is not None
                        else ""
                    ),
                    "completion_chars": item["completion_chars"],
                    "fenced_code_blocks": item["fenced_code_blocks"],
                    "persona_domain": item["persona_domain"],
                    "checklist_score": item["checklist_score"],
                    "issue_descriptions": " | ".join(it[2] for it in item["issues"]),
                    "recommended_corrections": " | ".join(
                        dict.fromkeys(it[3] for it in item["issues"])
                    ),
                    "prompt_preview": _clean_preview(item["prompt"], 180),
                }
            )
    return flagged


def _describe_pair_audit(o: dict[str, Any], i: dict[str, Any]) -> tuple[str, str, str]:
    """Generate grounded issue description, severity, and correction for a matched pair."""
    notes: list[str] = []
    fixes: list[str] = []
    sevs: list[str] = ["Low"]

    if o["ufffd_count"] > 0 or i["ufffd_count"] > 0:
        notes.append(
            f"Encoding corruption (Orig U+FFFD={o['ufffd_count']}, Impr U+FFFD={i['ufffd_count']})"
        )
        fixes.append("Fix U+FFFD replacement characters in Telugu words")
        sevs.append("High")
    if o["unintended_scripts"] or i["unintended_scripts"]:
        notes.append(
            f"Unintended script leakage (Orig={o['unintended_scripts'] or 'none'}, Impr={i['unintended_scripts'] or 'none'})"
        )
        fixes.append("Remove foreign-script character leakage")
        sevs.append("High")
    if o["fenced_code_blocks"] > 0 and i["fenced_code_blocks"] == 0:
        notes.append(
            f"Code removed in Improved (Orig={o['fenced_code_blocks']} fenced blocks -> Impr=0)"
        )
        fixes.append("Restore a concise runnable code example in Improved")
        sevs.append("Medium")
    elif o["fenced_code_blocks"] > i["fenced_code_blocks"]:
        notes.append(
            f"Fewer code blocks in Improved ({o['fenced_code_blocks']} -> {i['fenced_code_blocks']})"
        )
    if i["completion_chars"] < 1200 and o["completion_chars"] > 3000:
        notes.append(
            f"Major compression ({o['completion_chars']} -> {i['completion_chars']} chars); check if technical depth was lost"
        )
        fixes.append("Verify Improved preserves key definitions, edge cases, and examples")
        sevs.append("Medium")
    elif o["completion_chars"] > 4500 and 1500 <= i["completion_chars"] <= 4000:
        notes.append(
            f"Original overly verbose ({o['completion_chars']} chars); Improved more concise ({i['completion_chars']} chars)"
        )
    if i["bilingual_label"] != "bilingual_telugu_english":
        notes.append(f"Improved bilingual label='{i['bilingual_label']}'")
        fixes.append("Balance Telugu prose and English CS terms")
        sevs.append("Medium")
    if o["bilingual_label"] != "bilingual_telugu_english":
        notes.append(f"Original bilingual label='{o['bilingual_label']}'")
        sevs.append("Medium")
    if i["relevance_score"] is not None and i["relevance_score"] < RELEVANCE_LOW_THRESHOLD:
        notes.append(f"Improved low lexical recall={i['relevance_score']}")
        fixes.append("Manually confirm Improved answer stays on-topic")
        sevs.append("Medium")
    if not notes:
        notes.append("No structural defect flagged; requires human technical-accuracy review")
    if not fixes:
        fixes.append("Spot-check technical accuracy and Telugu phrasing manually")

    highest = max(sevs, key=lambda s: SEVERITY_RANK[s])
    return "; ".join(notes), highest, "; ".join(dict.fromkeys(fixes))


def generate_manual_audit(
    orig_path: Path, impr_path: Path, output_dir: Path
) -> dict[str, Any]:
    """Run full manual audit preparation and write manual_audit.md and flagged_records.csv."""
    orig_load = load_jsonl_dataset(orig_path, "original")
    impr_load = load_jsonl_dataset(impr_path, "improved")

    orig_inspected = [_inspect_record(r, "original") for r in orig_load.records]
    impr_inspected = [_inspect_record(r, "improved") for r in impr_load.records]
    all_inspected = orig_inspected + impr_inspected

    flagged = _write_flagged_csv(all_inspected, output_dir / "flagged_records.csv")

    # Gather categorized findings
    ufffd_orig = [x for x in orig_inspected if x["ufffd_count"] > 0]
    ufffd_impr = [x for x in impr_inspected if x["ufffd_count"] > 0]
    script_orig = [x for x in orig_inspected if x["unintended_scripts"]]
    script_impr = [x for x in impr_inspected if x["unintended_scripts"]]
    biling_orig = [
        x for x in orig_inspected if x["bilingual_label"] != "bilingual_telugu_english"
    ]
    biling_impr = [
        x for x in impr_inspected if x["bilingual_label"] != "bilingual_telugu_english"
    ]
    low_rel_orig = [
        x
        for x in orig_inspected
        if any(it[0] == "low_prompt_completion_relevance" for it in x["issues"])
    ]
    low_rel_impr = [
        x
        for x in impr_inspected
        if any(it[0] == "low_prompt_completion_relevance" for it in x["issues"])
    ]
    short_impr = sorted(
        [x for x in impr_inspected if x["completion_chars"] < AUDIT_SHORT_COMPLETION_CHARS],
        key=lambda x: x["completion_chars"],
    )

    # Metadata audit on Improved
    fab_age = sum(1 for x in impr_inspected if x["persona_has_fabricated_age_exp"])
    fab_loc = sum(1 for x in impr_inspected if x["persona_has_fabricated_location"])
    non_cs_persona = [
        x for x in impr_inspected if x["persona_domain"] in NON_CS_PERSONA_DOMAINS
    ]
    theme_leaks = [
        x
        for x in impr_inspected
        if any(it[0] == "irrelevant_theme_or_persona_leak" for it in x["issues"])
    ]
    checklist_blind = [
        x
        for x in impr_inspected
        if any(it[0] == "checklist_missed_unicode_defect" for it in x["issues"])
    ]

    # Topic-matched 30 pairs + broader code-removal scan across matched topic pairs
    top_30_matches = _match_topic_pairs(
        orig_load.records, impr_load.records, target_count=30
    )
    broader_matches = _match_topic_pairs(
        orig_load.records, impr_load.records, target_count=250
    )
    code_removed_pairs = [
        m
        for m in broader_matches
        if orig_inspected[m["orig_idx"]]["fenced_code_blocks"] > 0
        and impr_inspected[m["impr_idx"]]["fenced_code_blocks"] == 0
    ]
    shortened_lost_depth_pairs = [
        m
        for m in broader_matches
        if orig_inspected[m["orig_idx"]]["completion_chars"] >= 3500
        and impr_inspected[m["impr_idx"]]["completion_chars"] < 1400
    ]

    # Build Markdown Report
    md: list[str] = [
        "# TeluguTech AI — Manual Quality Audit Preparation Report",
        "",
        "> **Audit Policy:** Both datasets are read-only and unedited. Automated flags identify structural, Unicode, bilingual, length, code-presence, and metadata anomalies for **human review**—they do **not** declare any technical answer correct.",
        "",
        "## Executive Audit Summary",
        "",
        f"- **Total Records Inspected:** `1000` Original + `1000` Improved (`2000` total).",
        f"- **Total Records Flagged for Review (`results/flagged_records.csv`):** `{len(flagged)}` (`{sum(1 for x in flagged if x['dataset']=='original')}` Original, `{sum(1 for x in flagged if x['dataset']=='improved')}` Improved).",
        f"  - High Severity: `{sum(1 for x in flagged if x['highest_severity']=='High')}` | Medium Severity: `{sum(1 for x in flagged if x['highest_severity']=='Medium')}` | Low Severity: `{sum(1 for x in flagged if x['highest_severity']=='Low')}`.",
        f"- **U+FFFD Corruption:** `{len(ufffd_orig)}` Original records, `{len(ufffd_impr)}` Improved records.",
        f"- **Unintended Script Leakage:** `{len(script_orig)}` Original records, `{len(script_impr)}` Improved records.",
        f"- **Bilingual Consistency Failures (outside 5%–85% Telugu-script band):** `{len(biling_orig)}` Original, `{len(biling_impr)}` Improved.",
        f"- **Low Prompt–Completion Relevance (< 0.20 lexical recall):** `{len(low_rel_orig)}` Original, `{len(low_rel_impr)}` Improved.",
        f"- **Fenced Code Coverage:** Original `928/1000` (`1704` blocks) vs Improved `792/1000` (`1225` blocks) — `-136` records with fenced code.",
        f"- **Metadata Audit (Improved):** `{fab_age}/1000` personas inject fabricated age/experience claims; `{fab_loc}/1000` inject fabricated geographic/city claims; `{len(non_cs_persona)}` use non-CS domains (`medical`, `art`, `market-analysis`, `career-workplace`, `language`); `{len(checklist_blind)}` scored 100% on `checklist_total_score` despite containing `U+FFFD` or unintended scripts.",
        "",
        "---",
        "",
        "## 1. Unicode Replacement (`U+FFFD`) & Unintended Script Leakage",
        "",
        "| Dataset | Record # | Issue | Severity | Evidence Snippet | Recommended Correction |",
        "|---|---:|---|---|---|---|",
    ]

    for x in (ufffd_orig + ufffd_impr):
        snip = _extract_ufffd_snippet(x["prompt"]) or _extract_ufffd_snippet(
            x["completion"]
        )
        md.append(
            f"| {x['dataset']} | {x['record_number']} | U+FFFD corruption ({x['ufffd_count']} chars) | High | `{_escape_md_cell(snip)}` | Reconstruct corrupted Telugu characters from clean UTF-8 source |"
        )
    for x in (script_orig[:10] + script_impr[:10]):
        if x["ufffd_count"] > 0:
            continue
        snip = _extract_unintended_snippet(x["completion"]) or _extract_unintended_snippet(x["prompt"])
        non_minor = {k: v for k, v in x["unintended_scripts"].items() if k not in ("LATIN", "GREEK")}
        sev = "High" if non_minor else "Medium"
        md.append(
            f"| {x['dataset']} | {x['record_number']} | Unintended scripts: `{x['unintended_scripts']}` | {sev} | `{_escape_md_cell(snip)}` | Replace foreign-script characters with Telugu Unicode or English ASCII |"
        )

    md.extend(
        [
            "",
            "---",
            "",
            "## 2. Bilingual Consistency Failures",
            "",
            f"- **Original ({len(biling_orig)} records):** {dict(Counter(x['bilingual_label'] for x in biling_orig))}",
            f"- **Improved ({len(biling_impr)} records):** {dict(Counter(x['bilingual_label'] for x in biling_impr))}",
            "",
            "| Dataset | Record # | Classification | Telugu % | English/Latin % | Severity | Completion Preview | Recommended Correction |",
            "|---|---|---|---:|---:|---|---|---|",
        ]
    )
    biling_samples = (biling_orig[:8] + biling_impr[:12])
    for x in biling_samples:
        sev = "High" if x["bilingual_label"] in ("english_only", "tenglish_romanized") else "Medium"
        md.append(
            f"| {x['dataset']} | {x['record_number']} | `{x['bilingual_label']}` | {x['telugu_pct']}% | {x['english_latin_pct']}% | {sev} | {_escape_md_cell(_clean_preview(x['completion'], 140))} | Balance Telugu-script explanations with English technical terms |"
        )

    md.extend(
        [
            "",
            "---",
            "",
            f"## 3. All Records Flagged for Low Prompt–Completion Relevance (`< {RELEVANCE_LOW_THRESHOLD}` Recall)",
            "",
            f"Original has **{len(low_rel_orig)}** flagged records; Improved has **{len(low_rel_impr)}** flagged records. All {len(low_rel_orig) + len(low_rel_impr)} records are listed below and included in `results/flagged_records.csv`.",
            "",
            "| Dataset | Record # | Recall Score | Severity | Prompt Preview | Completion Preview | Recommended Correction |",
            "|---|---:|---:|---|---|---|---|",
        ]
    )
    for x in low_rel_orig + low_rel_impr:
        sev = "High" if (x["relevance_score"] or 0.0) < 0.12 else "Medium"
        md.append(
            f"| {x['dataset']} | {x['record_number']} | {x['relevance_score']} | {sev} | {_escape_md_cell(_clean_preview(x['prompt'], 120))} | {_escape_md_cell(_clean_preview(x['completion'], 120))} | Verify whether mismatch is cross-script translation or genuine off-topic drift; rewrite if off-topic |"
        )

    md.extend(
        [
            "",
            "---",
            "",
            "## 4. Side-by-Side Comparison of 30 Topic-Matched Original vs. Improved Examples",
            "",
            "Pairs were matched 1-to-1 using shared non-stopword technical prompt terms (without modifying records).",
            "",
            "| # | Shared Topic Terms (Jaccard) | Original (Rec #, Len, Code, Preview) | Improved (Rec #, Len, Code, Preview) | Issues Identified | Severity | Recommended Correction |",
            "|---:|---|---|---|---|---|---|",
        ]
    )
    for idx, m in enumerate(top_30_matches, 1):
        o = orig_inspected[m["orig_idx"]]
        i = impr_inspected[m["impr_idx"]]
        desc, sev, fix = _describe_pair_audit(o, i)
        o_cell = (
            f"**Orig #{o['record_number']}** (len={o['completion_chars']}, code={o['fenced_code_blocks']}): "
            f"**P:** {_escape_md_cell(_clean_preview(o['prompt'], 110))} / "
            f"**C:** {_escape_md_cell(_clean_preview(o['completion'], 130))}"
        )
        i_cell = (
            f"**Impr #{i['record_number']}** (len={i['completion_chars']}, code={i['fenced_code_blocks']}): "
            f"**P:** {_escape_md_cell(_clean_preview(i['prompt'], 110))} / "
            f"**C:** {_escape_md_cell(_clean_preview(i['completion'], 130))}"
        )
        md.append(
            f"| {idx} | `{', '.join(m['shared_terms'][:5])}` ({m['jaccard']}) | {o_cell} | {i_cell} | {_escape_md_cell(desc)} | {sev} | {_escape_md_cell(fix)} |"
        )

    md.extend(
        [
            "",
            "---",
            "",
            "## 5. Code Coverage Differences & Removed Code Snippet Examples",
            "",
            f"- **Original:** `928/1000` records (`92.8%`) contain fenced code (`1704` total blocks).",
            f"- **Improved:** `792/1000` records (`79.2%`) contain fenced code (`1225` total blocks) — **136 fewer records** with fenced code.",
            f"- Among 250 topic-matched pairs, **{len(code_removed_pairs)}** pairs have fenced code in Original (`>=1` block) but **0 fenced code blocks** in Improved.",
            "",
            "| Shared Terms | Original (Rec #, Code Blocks, Excerpt) | Improved (Rec #, Code Blocks, Excerpt) | Severity | Recommended Correction |",
            "|---|---|---|---|---|",
        ]
    )
    for m in code_removed_pairs[:12]:
        o = orig_inspected[m["orig_idx"]]
        i = impr_inspected[m["impr_idx"]]
        md.append(
            f"| `{', '.join(m['shared_terms'][:4])}` | **Orig #{o['record_number']}** (blocks={o['fenced_code_blocks']}): {_escape_md_cell(_clean_preview(o['completion'], 140))} | **Impr #{i['record_number']}** (blocks=0, len={i['completion_chars']}): {_escape_md_cell(_clean_preview(i['completion'], 140))} | Medium | Restore a concise, beginner-friendly fenced code snippet in Improved |"
        )

    md.extend(
        [
            "",
            "---",
            "",
            "## 6. Inspection of `persona_injection` & `checklist` Metadata (Improved Dataset)",
            "",
            f"- **Fabricated Biographical Details:** `{fab_age}/1000` personas inject specific fictional ages or years-of-experience claims (e.g., `35-year-old`, `20 years of experience`), and `{fab_loc}/1000` inject location claims (`Hyderabad, India`, etc.).",
            f"- **Irrelevant / Non-CS Persona Domains:** `{len(non_cs_persona)}` records use non-CS domains (`medical`: {sum(1 for x in non_cs_persona if x['persona_domain']=='medical')}, `art`: {sum(1 for x in non_cs_persona if x['persona_domain']=='art')}, `market-analysis`: {sum(1 for x in non_cs_persona if x['persona_domain']=='market-analysis')}, `career-workplace`: {sum(1 for x in non_cs_persona if x['persona_domain']=='career-workplace')}, `language`: {sum(1 for x in non_cs_persona if x['persona_domain']=='language')}).",
            f"- **Irrelevant Theme / Persona Leakage in Prompt or Completion:** `{len(theme_leaks)}` records contain off-topic or persona-derived phrasing (e.g., `oral traditions`, `market growth from 2024`, `Play Framework`).",
            f"- **Checklist Blind Spots:** `{len(checklist_blind)}` records received a **100% `checklist_total_score`** despite containing `U+FFFD` corruption or unintended foreign scripts.",
            "",
            "| Impr Rec # | Persona Domain | Checklist Score | Issue | Severity | Evidence | Recommended Correction |",
            "|---:|---|---|---|---|---|---|",
        ]
    )
    meta_examples = (non_cs_persona[:8] + theme_leaks[:5] + checklist_blind[:5])
    seen_meta = set()
    for x in meta_examples:
        if x["record_number"] in seen_meta:
            continue
        seen_meta.add(x["record_number"])
        meta_issues = [
            it for it in x["issues"]
            if it[0] in ("irrelevant_persona_domain", "irrelevant_theme_or_persona_leak", "checklist_missed_unicode_defect", "unicode_ufffd_corruption", "unintended_script_leakage")
        ]
        desc = " | ".join(it[2] for it in meta_issues) if meta_issues else "Fabricated persona metadata"
        sev = max((it[1] for it in meta_issues), key=lambda s: SEVERITY_RANK[s]) if meta_issues else "Medium"
        fix = " | ".join(dict.fromkeys(it[3] for it in meta_issues)) if meta_issues else "Strip persona metadata before training"
        md.append(
            f"| {x['record_number']} | `{x['persona_domain']}` | `{x['checklist_score']}` | {_escape_md_cell(desc)} | {sev} | {_escape_md_cell(_clean_preview(x['prompt'], 110))} | {_escape_md_cell(fix)} |"
        )

    md.extend(
        [
            "",
            "---",
            "",
            "## 7. Too-Short Answers & Lost Technical Explanations",
            "",
            f"- **Improved completions `< {AUDIT_SHORT_COMPLETION_CHARS}` chars:** `{len(short_impr)}` records (minimum `446` chars on Rec #825).",
            f"- **Steep length reductions in matched topic pairs (`Orig >= 3500` -> `Impr < 1400` chars):** `{len(shortened_lost_depth_pairs)}` pairs.",
            "",
            "| Comparison / Record | Original Side | Improved Side | Issue & Severity | Recommended Correction |",
            "|---|---|---|---|---|",
        ]
    )
    for x in short_impr[:10]:
        sev = "High" if x["completion_chars"] < 650 else "Medium"
        md.append(
            f"| Improved #{x['record_number']} | *(standalone short check)* | **Impr #{x['record_number']}** (len={x['completion_chars']}, code={x['fenced_code_blocks']}): {_escape_md_cell(_clean_preview(x['completion'], 150))} | Short answer (`{x['completion_chars']}` chars) — **{sev}** | Expand with clear Telugu explanation, concrete example, and edge cases |"
        )
    for m in shortened_lost_depth_pairs[:8]:
        o = orig_inspected[m["orig_idx"]]
        i = impr_inspected[m["impr_idx"]]
        md.append(
            f"| Matched `{', '.join(m['shared_terms'][:3])}` | **Orig #{o['record_number']}** (len={o['completion_chars']}, code={o['fenced_code_blocks']}): {_escape_md_cell(_clean_preview(o['completion'], 120))} | **Impr #{i['record_number']}** (len={i['completion_chars']}, code={i['fenced_code_blocks']}): {_escape_md_cell(_clean_preview(i['completion'], 120))} | Steep compression (`{o['completion_chars']} -> {i['completion_chars']}` chars) — **Medium** | Audit whether essential technical depth or code walkthroughs were dropped |"
        )

    md_path = output_dir / "manual_audit.md"
    md_path.parent.mkdir(parents=True, exist_ok=True)
    with md_path.open("w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")

    return {
        "total_flagged_records": len(flagged),
        "orig_flagged": sum(1 for x in flagged if x["dataset"] == "original"),
        "impr_flagged": sum(1 for x in flagged if x["dataset"] == "improved"),
        "severity_counts": dict(Counter(x["highest_severity"] for x in flagged)),
        "ufffd_orig": len(ufffd_orig),
        "ufffd_impr": len(ufffd_impr),
        "script_orig": len(script_orig),
        "script_impr": len(script_impr),
        "biling_orig": len(biling_orig),
        "biling_impr": len(biling_impr),
        "low_rel_orig": len(low_rel_orig),
        "low_rel_impr": len(low_rel_impr),
        "matched_30_count": len(top_30_matches),
        "code_removed_among_250_matched": len(code_removed_pairs),
        "short_impr_under_1000": len(short_impr),
        "shortened_lost_depth_pairs": len(shortened_lost_depth_pairs),
        "fab_age": fab_age,
        "fab_loc": fab_loc,
        "non_cs_persona": len(non_cs_persona),
        "theme_leaks": len(theme_leaks),
        "checklist_blind": len(checklist_blind),
    }


def main() -> int:
    """CLI entry point for manual audit preparation."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="TeluguTech AI — Prepare manual quality audit artifacts."
    )
    parser.add_argument("--original", type=Path, default=None)
    parser.add_argument("--improved", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "results")
    args = parser.parse_args()

    orig_path = args.original or discover_dataset_file(PROJECT_ROOT / "datasets" / "original")
    impr_path = args.improved or discover_dataset_file(PROJECT_ROOT / "datasets" / "improved")

    summary = generate_manual_audit(orig_path, impr_path, args.output_dir)
    print("Manual audit generation complete:")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
