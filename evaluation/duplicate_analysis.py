"""Exact, normalized, and shingle-based near-duplicate prompt/completion analysis."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any

from evaluation.dataset_loader import DatasetRecord

WHITESPACE_RE = re.compile(r"\s+")
TOKEN_RE = re.compile(r"[\w\u0C00-\u0C7F]+", re.UNICODE)


def _normalize_text(text: str) -> str:
    """Lowercase and collapse whitespace for normalized duplicate matching."""
    return WHITESPACE_RE.sub(" ", text.strip().lower())


def _word_shingles(text: str, k: int = 5) -> set[tuple[str, ...]]:
    """Build k-word shingles over Unicode word tokens (including Telugu script)."""
    tokens = TOKEN_RE.findall(text.lower())
    if len(tokens) < k:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def _find_near_duplicate_pairs(
    texts: list[str], line_numbers: list[int], threshold: float = 0.80, k: int = 5
) -> list[dict[str, Any]]:
    """Detect non-identical pairs with shingle Jaccard similarity >= threshold."""
    shingle_sets: list[set[tuple[str, ...]]] = [_word_shingles(t, k=k) for t in texts]
    inverted: dict[tuple[str, ...], list[int]] = defaultdict(list)

    for idx, sset in enumerate(shingle_sets):
        # Skip tiny texts (< 5 tokens) from shingle near-dup matching to avoid noise.
        if len(sset) < 3:
            continue
        for sh in sset:
            inverted[sh].append(idx)

    candidate_shared: Counter[tuple[int, int]] = Counter()
    for postings in inverted.values():
        if len(postings) < 2 or len(postings) > 50:
            # Postings > 50 indicate ubiquitous boilerplate shingles; skip for speed,
            # while rarer shingles still catch true near-duplicates.
            if len(postings) > 50:
                continue
        for i_pos in range(len(postings)):
            a = postings[i_pos]
            for j_pos in range(i_pos + 1, len(postings)):
                b = postings[j_pos]
                candidate_shared[(a, b)] += 1

    near_dups: list[dict[str, Any]] = []
    for (a, b), inter in candidate_shared.items():
        len_a = len(shingle_sets[a])
        len_b = len(shingle_sets[b])
        union = len_a + len_b - inter
        if union <= 0:
            continue
        jaccard = inter / union
        if jaccard >= threshold and texts[a] != texts[b]:
            near_dups.append(
                {
                    "line_a": line_numbers[a],
                    "line_b": line_numbers[b],
                    "jaccard_similarity": round(jaccard, 4),
                }
            )

    near_dups.sort(key=lambda d: -d["jaccard_similarity"])
    return near_dups


def _summarize_exact_and_normalized(
    texts: list[str], line_numbers: list[int]
) -> dict[str, Any]:
    """Compute exact and whitespace-normalized duplicate counts for a list of strings."""
    total = len(texts)
    non_empty_indices = [i for i, t in enumerate(texts) if t.strip()]
    non_empty_count = len(non_empty_indices)

    exact_counts: Counter[str] = Counter(texts[i] for i in non_empty_indices)
    norm_counts: Counter[str] = Counter(
        _normalize_text(texts[i]) for i in non_empty_indices
    )

    exact_unique = len(exact_counts)
    norm_unique = len(norm_counts)

    exact_dup_records = non_empty_count - exact_unique
    norm_dup_records = non_empty_count - norm_unique

    exact_dup_groups = [
        {"count": cnt, "preview": txt[:100]}
        for txt, cnt in exact_counts.most_common(10)
        if cnt > 1
    ]
    norm_dup_groups = [
        {"count": cnt, "preview": txt[:100]}
        for txt, cnt in norm_counts.most_common(10)
        if cnt > 1
    ]

    near_dups = _find_near_duplicate_pairs(
        [texts[i] for i in non_empty_indices],
        [line_numbers[i] for i in non_empty_indices],
        threshold=0.80,
        k=5,
    )

    return {
        "evaluated_non_empty_count": non_empty_count,
        "total_records": total,
        "exact_unique_count": exact_unique,
        "exact_duplicate_count": exact_dup_records,
        "exact_duplicate_rate": round(exact_dup_records / total, 4) if total else 0.0,
        "exact_uniqueness_rate": round(exact_unique / total, 4) if total else 0.0,
        "normalized_unique_count": norm_unique,
        "normalized_duplicate_count": norm_dup_records,
        "normalized_duplicate_rate": round(norm_dup_records / total, 4)
        if total
        else 0.0,
        "normalized_uniqueness_rate": round(norm_unique / total, 4) if total else 0.0,
        "near_duplicate_pair_count": len(near_dups),
        "sample_exact_duplicates": exact_dup_groups,
        "sample_normalized_duplicates": norm_dup_groups,
        "sample_near_duplicate_pairs": near_dups[:10],
    }


def analyze_duplicates(records: list[DatasetRecord]) -> dict[str, Any]:
    """Run exact, normalized, and near-duplicate checks on prompts and completions."""
    line_numbers = [r.line_number for r in records]
    prompts = [r.prompt for r in records]
    completions = [r.completion for r in records]

    return {
        "prompts": _summarize_exact_and_normalized(prompts, line_numbers),
        "completions": _summarize_exact_and_normalized(completions, line_numbers),
    }
