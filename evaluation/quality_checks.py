"""Automated structural, linguistic, relevance, repetition, and code quality checks.

IMPORTANT: Automated checks assess surface structure, formatting, script cleanliness,
and lexical alignment. They do NOT verify technical, mathematical, or pedagogical
correctness, which requires human/domain-expert review.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from evaluation.dataset_loader import DatasetRecord
from evaluation.language_analysis import analyze_text_language

# Thresholds documented in README and evaluation reports.
SHORT_COMPLETION_THRESHOLD = 150
EXCESSIVE_LENGTH_THRESHOLD = 4500
VERY_EXCESSIVE_LENGTH_THRESHOLD = 6000
RELEVANCE_LOW_THRESHOLD = 0.20

STOPWORDS: set[str] = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "from",
    "are",
    "was",
    "were",
    "have",
    "has",
    "had",
    "will",
    "would",
    "can",
    "could",
    "should",
    "into",
    "about",
    "what",
    "when",
    "where",
    "which",
    "how",
    "why",
    "who",
    "explain",
    "describe",
    "write",
    "give",
    "provide",
    "simple",
    "example",
    "examples",
    "detail",
    "details",
    "concept",
    "using",
    "use",
    "your",
    "you",
    "not",
    "but",
    "also",
    "between",
    "their",
    "they",
    "there",
    "then",
    "than",
    "such",
    "only",
    "more",
    "most",
    "some",
    "each",
    "both",
    "make",
    "sure",
    "note",
    "task",
    "in",
    "on",
    "of",
    "to",
    "is",
    "it",
    "as",
    "at",
    "by",
    "or",
    "an",
    "be",
    # Common Telugu / Tenglish prompt boilerplate
    "వివరణ",
    "వివరించండి",
    "ఉదాహరణ",
    "ఉదాహరణలతో",
    "గురించి",
    "అంటే",
    "ఏమిటి",
    "మరియు",
    "తెలుగు",
    "ఇంగ్లీష్",
    "లో",
    "ఒక",
    "పని",
    "ante",
    "emiti",
    "mariyu",
    "telugu",
    "english",
    "lo",
    "ni",
    "ki",
}

TOKEN_RE = re.compile(r"[a-zA-Z0-9_\+\#]{2,}|[\u0C00-\u0C7F]{2,}")
FENCE_RE = re.compile(r"```([^\n`]*)\n(.*?)```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")


def _extract_content_terms(text: str) -> set[str]:
    """Extract normalized non-stopword English/Telugu terms for lexical relevance."""
    tokens = {tok.lower() for tok in TOKEN_RE.findall(text)}
    return {t for t in tokens if t not in STOPWORDS and not t.isdigit()}


def _compute_prompt_completion_relevance(prompt: str, completion: str) -> dict[str, Any]:
    """Compute transparent lexical term recall of prompt content terms in completion.

    Formula:
      relevance_score = |terms(prompt) ∩ terms(completion)| / |terms(prompt)|
    Limitation:
      Measures lexical overlap only; cannot detect synonyms, cross-script translations
      (e.g., English term in prompt explained solely in Telugu script), or factual accuracy.
    """
    p_terms = _extract_content_terms(prompt)
    if not p_terms:
        return {"score": None, "evaluable": False, "matched_terms": 0, "prompt_terms": 0}
    c_terms = _extract_content_terms(completion)
    matched = p_terms & c_terms
    score = len(matched) / len(p_terms)
    return {
        "score": round(score, 4),
        "evaluable": len(p_terms) >= 3,
        "matched_terms": len(matched),
        "prompt_terms": len(p_terms),
    }


def _check_incomplete_answer(completion: str) -> list[str]:
    """Detect structural signs of an empty, truncated, or incomplete completion."""
    reasons: list[str] = []
    stripped = completion.strip()
    if not stripped:
        return ["empty_completion"]
    if len(stripped) < SHORT_COMPLETION_THRESHOLD:
        reasons.append(f"too_short(<{SHORT_COMPLETION_THRESHOLD}_chars)")
    if stripped.count("```") % 2 != 0:
        reasons.append("unclosed_code_fence")
    if stripped.endswith(("...", "…")):
        reasons.append("trailing_ellipsis")
    last_line = stripped.splitlines()[-1].strip()
    if re.match(r"^(\d+\.|\*|-)\s*$", last_line) or last_line.endswith((":", "—", "–")):
        reasons.append("dangling_heading_or_list_item")
    return reasons


def _check_repetitive_content(completion: str) -> dict[str, Any]:
    """Detect intra-completion repeated lines and repeated 5-word n-gram loops."""
    lines = [ln.strip() for ln in completion.splitlines() if len(ln.strip()) >= 25]
    line_counts = Counter(lines)
    max_line_repeat = max(line_counts.values()) if line_counts else 0
    repeated_line_excess = sum(cnt - 1 for cnt in line_counts.values() if cnt > 1)
    dup_line_ratio = repeated_line_excess / len(lines) if lines else 0.0

    words = re.findall(r"[\w\u0C00-\u0C7F]+", completion.lower())
    max_ngram_repeat = 0
    if len(words) >= 5:
        ngrams = Counter(tuple(words[i : i + 5]) for i in range(len(words) - 4))
        max_ngram_repeat = max(ngrams.values()) if ngrams else 0

    is_repetitive = (
        max_line_repeat >= 3 or dup_line_ratio > 0.20 or max_ngram_repeat >= 4
    )
    return {
        "is_repetitive": is_repetitive,
        "max_line_repeat": max_line_repeat,
        "duplicate_line_ratio": round(dup_line_ratio, 4),
        "max_5gram_repeat": max_ngram_repeat,
    }


def _check_balanced_delimiters(code: str) -> bool:
    """Basic bracket/paren balance check outside single/double quoted strings."""
    pairs = {")": "(", "]": "[", "}": "{"}
    opens = set(pairs.values())
    stack: list[str] = []
    in_quote: str | None = None
    escaped = False

    for ch in code:
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_quote is not None:
            escaped = True
            continue
        if ch in ("'", '"'):
            if in_quote == ch:
                in_quote = None
            elif in_quote is None:
                in_quote = ch
            continue
        if in_quote is not None:
            continue
        if ch in opens:
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack[-1] != pairs[ch]:
                return False
            stack.pop()
    return len(stack) == 0


def _check_code_snippets(completion: str) -> dict[str, Any]:
    """Inspect fenced and inline code presence and run basic formatting checks."""
    fence_count = completion.count("```")
    has_unclosed_fence = fence_count % 2 != 0
    blocks = FENCE_RE.findall(completion)
    has_fenced = len(blocks) > 0 or fence_count > 0
    has_inline = bool(INLINE_CODE_RE.search(completion))

    tagged_blocks = 0
    empty_blocks = 0
    mixed_indent_blocks = 0
    balanced_delim_blocks = 0

    for lang_tag, body in blocks:
        if lang_tag.strip():
            tagged_blocks += 1
        if not body.strip():
            empty_blocks += 1
            continue
        indented_lines = [
            ln for ln in body.splitlines() if ln.startswith(" ") or ln.startswith("\t")
        ]
        has_spaces = any(ln.startswith(" ") for ln in indented_lines)
        has_tabs = any(ln.startswith("\t") for ln in indented_lines)
        if has_spaces and has_tabs:
            mixed_indent_blocks += 1
        if _check_balanced_delimiters(body):
            balanced_delim_blocks += 1

    non_empty_blocks = len(blocks) - empty_blocks
    formatting_clean = (
        not has_unclosed_fence
        and empty_blocks == 0
        and mixed_indent_blocks == 0
        and (non_empty_blocks == 0 or balanced_delim_blocks == non_empty_blocks)
    )

    return {
        "has_fenced_code": has_fenced,
        "has_inline_code": has_inline,
        "has_any_code": has_fenced or has_inline,
        "fenced_block_count": len(blocks),
        "tagged_block_count": tagged_blocks,
        "empty_block_count": empty_blocks,
        "mixed_indent_block_count": mixed_indent_blocks,
        "balanced_delim_block_count": balanced_delim_blocks,
        "has_unclosed_fence": has_unclosed_fence,
        "formatting_clean": formatting_clean,
    }


def run_quality_checks(records: list[DatasetRecord]) -> dict[str, Any]:
    """Run all automated quality checks identically across dataset records."""
    n = len(records)

    bilingual_consistent = 0
    unintended_or_corrupt = 0
    incomplete_count = 0
    repetitive_count = 0
    excessively_lengthy_count = 0
    very_excessively_lengthy_count = 0

    relevance_scores: list[float] = []
    evaluable_relevance_count = 0
    low_relevance_count = 0

    has_fenced_code_count = 0
    has_any_code_count = 0
    total_fenced_blocks = 0
    tagged_fenced_blocks = 0
    unclosed_fence_records = 0
    code_format_clean_records = 0

    structural_clean_count = 0
    incomplete_reason_counts: Counter[str] = Counter()
    flagged_for_manual_review: list[dict[str, Any]] = []

    for rec in records:
        p_lang = analyze_text_language(rec.prompt)
        c_lang = analyze_text_language(rec.completion)

        is_bilingual_ok = (
            c_lang["label"] == "bilingual_telugu_english"
            and c_lang["ufffd_count"] == 0
            and p_lang["ufffd_count"] == 0
        )
        if is_bilingual_ok:
            bilingual_consistent += 1

        has_unintended = (
            p_lang["ufffd_count"] > 0
            or c_lang["ufffd_count"] > 0
            or bool(p_lang["unintended_scripts"])
            or bool(c_lang["unintended_scripts"])
        )
        if has_unintended:
            unintended_or_corrupt += 1

        incomplete_reasons = _check_incomplete_answer(rec.completion)
        if incomplete_reasons:
            incomplete_count += 1
            for reason in incomplete_reasons:
                incomplete_reason_counts[reason] += 1

        rep = _check_repetitive_content(rec.completion)
        if rep["is_repetitive"]:
            repetitive_count += 1

        comp_len = len(rec.completion)
        is_excessive = comp_len > EXCESSIVE_LENGTH_THRESHOLD
        if is_excessive:
            excessively_lengthy_count += 1
        if comp_len > VERY_EXCESSIVE_LENGTH_THRESHOLD:
            very_excessively_lengthy_count += 1

        rel = _compute_prompt_completion_relevance(rec.prompt, rec.completion)
        if rel["score"] is not None:
            relevance_scores.append(rel["score"])
        is_low_relevance = False
        if rel["evaluable"]:
            evaluable_relevance_count += 1
            if rel["score"] < RELEVANCE_LOW_THRESHOLD:
                low_relevance_count += 1
                is_low_relevance = True

        code_info = _check_code_snippets(rec.completion)
        if code_info["has_fenced_code"]:
            has_fenced_code_count += 1
            total_fenced_blocks += code_info["fenced_block_count"]
            tagged_fenced_blocks += code_info["tagged_block_count"]
            if code_info["has_unclosed_fence"]:
                unclosed_fence_records += 1
            if code_info["formatting_clean"]:
                code_format_clean_records += 1
        if code_info["has_any_code"]:
            has_any_code_count += 1

        is_structurally_clean = (
            not incomplete_reasons
            and not rep["is_repetitive"]
            and not code_info["has_unclosed_fence"]
        )
        if is_structurally_clean:
            structural_clean_count += 1

        # Flag records with concrete automated defects for manual review.
        issues: list[str] = []
        if has_unintended:
            issues.append("unintended_script_or_ufffd")
        if incomplete_reasons:
            issues.extend(incomplete_reasons)
        if rep["is_repetitive"]:
            issues.append("repetitive_content")
        if is_low_relevance:
            issues.append(f"low_lexical_relevance({rel['score']})")
        if code_info["has_fenced_code"] and not code_info["formatting_clean"]:
            issues.append("code_formatting_warning")

        if issues and len(flagged_for_manual_review) < 25:
            flagged_for_manual_review.append(
                {
                    "line_number": rec.line_number,
                    "issues": issues,
                    "prompt_preview": rec.prompt[:120].replace("\n", " "),
                    "completion_length": comp_len,
                }
            )

    mean_relevance = (
        round(sum(relevance_scores) / len(relevance_scores), 4)
        if relevance_scores
        else 0.0
    )
    relevance_pass_rate = (
        round((evaluable_relevance_count - low_relevance_count) / evaluable_relevance_count, 4)
        if evaluable_relevance_count
        else 0.0
    )

    return {
        "disclaimer": (
            "Automated quality checks evaluate structural completeness, Unicode script "
            "cleanliness, repetition, lexical relevance, verbosity thresholds, and code "
            "block formatting. They do NOT establish technical or factual accuracy; "
            "manual domain-expert review is required."
        ),
        "thresholds": {
            "short_completion_chars": SHORT_COMPLETION_THRESHOLD,
            "excessive_length_chars": EXCESSIVE_LENGTH_THRESHOLD,
            "very_excessive_length_chars": VERY_EXCESSIVE_LENGTH_THRESHOLD,
            "low_relevance_recall_threshold": RELEVANCE_LOW_THRESHOLD,
        },
        "language_consistency": {
            "bilingual_consistent_records": bilingual_consistent,
            "bilingual_consistency_rate": round(bilingual_consistent / n, 4) if n else 0.0,
            "unintended_script_or_ufffd_records": unintended_or_corrupt,
            "unintended_script_or_ufffd_rate": round(unintended_or_corrupt / n, 4)
            if n
            else 0.0,
        },
        "completeness_and_structure": {
            "incomplete_answer_records": incomplete_count,
            "incomplete_answer_rate": round(incomplete_count / n, 4) if n else 0.0,
            "incomplete_reasons": dict(incomplete_reason_counts.most_common()),
            "repetitive_content_records": repetitive_count,
            "repetitive_content_rate": round(repetitive_count / n, 4) if n else 0.0,
            "structurally_clean_records": structural_clean_count,
            "structural_cleanliness_rate": round(structural_clean_count / n, 4)
            if n
            else 0.0,
        },
        "length_and_verbosity": {
            "excessively_lengthy_records": excessively_lengthy_count,
            "excessively_lengthy_rate": round(excessively_lengthy_count / n, 4)
            if n
            else 0.0,
            "very_excessively_lengthy_records": very_excessively_lengthy_count,
            "very_excessively_lengthy_rate": round(very_excessively_lengthy_count / n, 4)
            if n
            else 0.0,
        },
        "prompt_completion_relevance": {
            "method": "Prompt non-stopword lexical term recall in completion",
            "evaluable_records": evaluable_relevance_count,
            "mean_lexical_recall": mean_relevance,
            "low_relevance_records": low_relevance_count,
            "relevance_pass_rate": relevance_pass_rate,
        },
        "code_snippets_and_formatting": {
            "records_with_fenced_code": has_fenced_code_count,
            "fenced_code_presence_rate": round(has_fenced_code_count / n, 4) if n else 0.0,
            "records_with_any_code": has_any_code_count,
            "any_code_presence_rate": round(has_any_code_count / n, 4) if n else 0.0,
            "total_fenced_blocks": total_fenced_blocks,
            "language_tagged_block_rate": round(
                tagged_fenced_blocks / total_fenced_blocks, 4
            )
            if total_fenced_blocks
            else 0.0,
            "unclosed_fence_records": unclosed_fence_records,
            "code_format_clean_among_fenced_rate": round(
                code_format_clean_records / has_fenced_code_count, 4
            )
            if has_fenced_code_count
            else 0.0,
        },
        "manual_review_flags_sample": flagged_for_manual_review,
    }
