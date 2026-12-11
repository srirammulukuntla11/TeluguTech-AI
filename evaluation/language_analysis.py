"""Telugu-English Unicode script, Tenglish, and language consistency analysis."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Any

from evaluation.dataset_loader import DatasetRecord

# Common Romanized Telugu (Tenglish) function words / grammatical markers observed
# in code-mixed student prompts and conversational explanations.
TENGLISH_MARKERS: set[str] = {
    "ante",
    "emiti",
    "ela",
    "mariyu",
    "kosam",
    "gurinchi",
    "cheppandi",
    "vivarinchandi",
    "chestundi",
    "chestundo",
    "avuthundi",
    "avtundi",
    "manam",
    "oka",
    "idi",
    "adi",
    "enduku",
    "eppudu",
    "kuda",
    "unna",
    "untundi",
    "unte",
    "lekapothe",
    "chuddam",
    "nerchukundam",
    "artham",
    "udaharana",
    "telugu",
    "lo",
    "ni",
    "ki",
    "tho",
    "nundi",
    "dwara",
    "vaatini",
    "ee",
}

LATIN_WORD_RE = re.compile(r"\b[a-zA-Z]{2,}\b")

# Common Greek/math symbols legitimately used in CS/engineering notation (e.g. Big-O, ML).
ALLOWED_MATH_GREEK_CODEPOINTS: set[int] = {
    0x0394,  # Δ
    0x0398,  # Θ
    0x03A3,  # Σ
    0x03A9,  # Ω
    0x03B1,  # α
    0x03B2,  # β
    0x03B3,  # γ
    0x03B4,  # δ
    0x03B5,  # ε
    0x03B8,  # θ
    0x03BB,  # λ
    0x03BC,  # μ
    0x03C0,  # π
    0x03C3,  # σ
    0x03C4,  # τ
    0x03C6,  # φ
    0x03C9,  # ω
}


def _classify_alpha_char(ch: str) -> tuple[str, str | None]:
    """Classify an alphabetic character into (category, unintended_script_name).

    Categories: 'telugu', 'latin', 'allowed_math_greek', 'unintended_other'.
    """
    cp = ord(ch)
    if 0x0C00 <= cp <= 0x0C7F:
        return "telugu", None
    if (0x0041 <= cp <= 0x005A) or (0x0061 <= cp <= 0x007A):
        return "latin", None
    if cp in ALLOWED_MATH_GREEK_CODEPOINTS:
        return "allowed_math_greek", None

    # Identify the unintended script name cleanly.
    if 0x0900 <= cp <= 0x097F:
        return "unintended_other", "Devanagari"
    if 0x4E00 <= cp <= 0x9FFF or 0x3400 <= cp <= 0x4DBF:
        return "unintended_other", "CJK"
    if 0x0400 <= cp <= 0x04FF:
        return "unintended_other", "Cyrillic"
    if 0x0B80 <= cp <= 0x0BFF:
        return "unintended_other", "Tamil"
    if 0x0C80 <= cp <= 0x0CFF:
        return "unintended_other", "Kannada"
    if 0x0D00 <= cp <= 0x0D7F:
        return "unintended_other", "Malayalam"
    if 0x0980 <= cp <= 0x09FF:
        return "unintended_other", "Bengali"
    if 0x0600 <= cp <= 0x06FF:
        return "unintended_other", "Arabic"
    if 0x0A80 <= cp <= 0x0AFF:
        return "unintended_other", "Gujarati"
    if 0x0A00 <= cp <= 0x0A7F:
        return "unintended_other", "Gurmukhi"
    if 0x0590 <= cp <= 0x05FF:
        return "unintended_other", "Hebrew"
    if 0x0E00 <= cp <= 0x0E7F:
        return "unintended_other", "Thai"
    if 0xAC00 <= cp <= 0xD7AF or 0x1100 <= cp <= 0x11FF:
        return "unintended_other", "Hangul"

    try:
        prefix = unicodedata.name(ch).split()[0]
    except ValueError:
        prefix = f"U+{cp:04X}"
    return "unintended_other", prefix


def _detect_tenglish_hits(text: str) -> int:
    """Count Romanized Telugu marker words inside Latin tokens."""
    tokens = [t.lower() for t in LATIN_WORD_RE.findall(text)]
    return sum(1 for tok in tokens if tok in TENGLISH_MARKERS)


def analyze_text_language(text: str) -> dict[str, Any]:
    """Analyze character-level script distribution and language label for one string."""
    if not text or not text.strip():
        return {
            "label": "empty",
            "telugu_chars": 0,
            "latin_chars": 0,
            "other_alpha_chars": 0,
            "total_alpha_chars": 0,
            "telugu_ratio": 0.0,
            "latin_ratio": 0.0,
            "other_ratio": 0.0,
            "ufffd_count": 0,
            "tenglish_marker_hits": 0,
            "unintended_scripts": {},
        }

    telugu_chars = 0
    latin_chars = 0
    other_alpha_chars = 0
    unintended_scripts: Counter[str] = Counter()
    ufffd_count = text.count("\ufffd")

    for ch in text:
        cp = ord(ch)
        # Note: Telugu combining vowel signs / virama (0x0C00-0x0C7F) are Mn/Mc,
        # not isalpha(), so check the Telugu Unicode block explicitly first.
        if 0x0C00 <= cp <= 0x0C7F:
            telugu_chars += 1
        elif ch.isalpha():
            cat, script_name = _classify_alpha_char(ch)
            if cat == "latin":
                latin_chars += 1
            elif cat == "allowed_math_greek":
                # Keep out of unintended scripts; do not count as Telugu/English prose.
                pass
            else:
                other_alpha_chars += 1
                if script_name:
                    unintended_scripts[script_name] += 1

    total_alpha = telugu_chars + latin_chars + other_alpha_chars
    telugu_ratio = telugu_chars / total_alpha if total_alpha else 0.0
    latin_ratio = latin_chars / total_alpha if total_alpha else 0.0
    other_ratio = other_alpha_chars / total_alpha if total_alpha else 0.0
    tenglish_hits = _detect_tenglish_hits(text)

    if total_alpha == 0:
        label = "non_alphabetic_or_symbols"
    elif telugu_chars > 0 and latin_chars > 0:
        if telugu_ratio >= 0.85:
            label = "telugu_dominant"
        elif telugu_ratio >= 0.05:
            label = "bilingual_telugu_english"
        else:
            label = "english_dominant_with_minimal_telugu"
    elif telugu_chars > 0:
        label = "telugu_only"
    elif latin_chars > 0:
        label = "tenglish_romanized" if tenglish_hits >= 2 else "english_only"
    else:
        label = "other_script_only"

    return {
        "label": label,
        "telugu_chars": telugu_chars,
        "latin_chars": latin_chars,
        "other_alpha_chars": other_alpha_chars,
        "total_alpha_chars": total_alpha,
        "telugu_ratio": round(telugu_ratio, 4),
        "latin_ratio": round(latin_ratio, 4),
        "other_ratio": round(other_ratio, 4),
        "ufffd_count": ufffd_count,
        "tenglish_marker_hits": tenglish_hits,
        "unintended_scripts": dict(unintended_scripts),
    }


def analyze_dataset_languages(records: list[DatasetRecord]) -> dict[str, Any]:
    """Analyze Telugu, English, Tenglish, and unintended script metrics across a dataset."""
    n = len(records)
    prompt_labels: Counter[str] = Counter()
    completion_labels: Counter[str] = Counter()
    prompt_unintended_scripts: Counter[str] = Counter()
    completion_unintended_scripts: Counter[str] = Counter()

    p_totals = {"telugu": 0, "latin": 0, "other": 0}
    c_totals = {"telugu": 0, "latin": 0, "other": 0}

    p_ufffd_records = 0
    c_ufffd_records = 0
    p_unintended_records = 0
    c_unintended_records = 0
    any_unintended_or_corrupt_records = 0
    bilingual_consistent_records = 0
    telugu_present_in_completion = 0
    english_present_in_completion = 0

    flagged_script_samples: list[dict[str, Any]] = []

    for rec in records:
        p_info = analyze_text_language(rec.prompt)
        c_info = analyze_text_language(rec.completion)

        prompt_labels[p_info["label"]] += 1
        completion_labels[c_info["label"]] += 1

        p_totals["telugu"] += p_info["telugu_chars"]
        p_totals["latin"] += p_info["latin_chars"]
        p_totals["other"] += p_info["other_alpha_chars"]

        c_totals["telugu"] += c_info["telugu_chars"]
        c_totals["latin"] += c_info["latin_chars"]
        c_totals["other"] += c_info["other_alpha_chars"]

        if p_info["ufffd_count"] > 0:
            p_ufffd_records += 1
        if c_info["ufffd_count"] > 0:
            c_ufffd_records += 1

        if p_info["unintended_scripts"]:
            p_unintended_records += 1
            for k in p_info["unintended_scripts"]:
                prompt_unintended_scripts[k] += 1

        if c_info["unintended_scripts"]:
            c_unintended_records += 1
            for k in c_info["unintended_scripts"]:
                completion_unintended_scripts[k] += 1

        has_defect = (
            p_info["ufffd_count"] > 0
            or c_info["ufffd_count"] > 0
            or bool(p_info["unintended_scripts"])
            or bool(c_info["unintended_scripts"])
        )
        if has_defect:
            any_unintended_or_corrupt_records += 1
            if len(flagged_script_samples) < 15:
                flagged_script_samples.append(
                    {
                        "line_number": rec.line_number,
                        "prompt_ufffd": p_info["ufffd_count"],
                        "completion_ufffd": c_info["ufffd_count"],
                        "prompt_unintended_scripts": p_info["unintended_scripts"],
                        "completion_unintended_scripts": c_info["unintended_scripts"],
                    }
                )

        if c_info["telugu_chars"] > 0:
            telugu_present_in_completion += 1
        if c_info["latin_chars"] > 0:
            english_present_in_completion += 1

        # Bilingual consistency for TeluguTech AI:
        # Completion should use genuine Telugu-English bilingual framing (Telugu script
        # share between 5% and 85%, plus English technical terminology in Latin script),
        # and have no U+FFFD encoding corruption.
        is_bilingual_ok = (
            c_info["label"] == "bilingual_telugu_english"
            and c_info["ufffd_count"] == 0
            and p_info["ufffd_count"] == 0
        )
        if is_bilingual_ok:
            bilingual_consistent_records += 1

    def _char_share(totals: dict[str, int]) -> dict[str, float]:
        denom = totals["telugu"] + totals["latin"] + totals["other"]
        if denom == 0:
            return {"telugu_pct": 0.0, "english_latin_pct": 0.0, "other_pct": 0.0}
        return {
            "telugu_pct": round(100.0 * totals["telugu"] / denom, 2),
            "english_latin_pct": round(100.0 * totals["latin"] / denom, 2),
            "other_pct": round(100.0 * totals["other"] / denom, 2),
        }

    return {
        "prompt_language_distribution": dict(prompt_labels.most_common()),
        "completion_language_distribution": dict(completion_labels.most_common()),
        "prompt_char_share": _char_share(p_totals),
        "completion_char_share": _char_share(c_totals),
        "completion_telugu_presence_rate": round(telugu_present_in_completion / n, 4)
        if n
        else 0.0,
        "completion_english_presence_rate": round(english_present_in_completion / n, 4)
        if n
        else 0.0,
        "bilingual_consistency_count": bilingual_consistent_records,
        "bilingual_consistency_rate": round(bilingual_consistent_records / n, 4)
        if n
        else 0.0,
        "unintended_content_and_encoding": {
            "prompt_ufffd_records": p_ufffd_records,
            "completion_ufffd_records": c_ufffd_records,
            "prompt_unintended_script_records": p_unintended_records,
            "completion_unintended_script_records": c_unintended_records,
            "any_defect_records": any_unintended_or_corrupt_records,
            "clean_script_rate": round((n - any_unintended_or_corrupt_records) / n, 4)
            if n
            else 0.0,
            "prompt_unintended_scripts_doc_counts": dict(
                prompt_unintended_scripts.most_common()
            ),
            "completion_unintended_scripts_doc_counts": dict(
                completion_unintended_scripts.most_common()
            ),
            "sample_flagged_records": flagged_script_samples,
        },
    }
