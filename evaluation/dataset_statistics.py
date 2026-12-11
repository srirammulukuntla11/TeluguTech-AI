"""Dataset-level structural, length, schema, metadata, and topic statistics."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

import numpy as np

from evaluation.dataset_loader import DatasetRecord, LoadResult

# Transparent, deterministic CS/engineering topic taxonomy applied identically to
# both datasets based on prompt + completion text (independent of metadata fields).
TOPIC_PATTERNS: dict[str, list[str]] = {
    "Programming & Languages": [
        r"\bpython\b",
        r"\bjava\b",
        r"\bc\+\+\b",
        r"\bc#\b",
        r"\bjavascript\b",
        r"\btypescript\b",
        r"\brust\b",
        r"\bgolang\b",
        r"\boop\b",
        r"\binheritance\b",
        r"\bpolymorphism\b",
        r"\bencapsulation\b",
        r"\btype casting\b",
        r"\brecursion\b",
        r"\bfunction\b",
        r"\bpointer\b",
        r"\bexception handling\b",
        r"\bvariable\b",
        r"ప్రోగ్రామింగ్",
        r"వేరియబుల్",
        r"ఫంక్షన్",
        r"ఇన్‌హెరిటెన్స్",
    ],
    "Data Structures & Algorithms": [
        r"\bdsa\b",
        r"\balgorithm\b",
        r"\bdata structure\b",
        r"\blinked list\b",
        r"\bbinary tree\b",
        r"\bbst\b",
        r"\bgraph\b",
        r"\bstack\b",
        r"\bqueue\b",
        r"\bheap\b",
        r"\bhash table\b",
        r"\bhashmap\b",
        r"\bsorting\b",
        r"\bsearching\b",
        r"\bbinary search\b",
        r"\bdynamic programming\b",
        r"\btime complexity\b",
        r"\bspace complexity\b",
        r"\bbig[\s\-]?o\b",
        r"డేటా స్ట్రక్చర్",
        r"అల్గారిథమ్",
    ],
    "Databases & SQL": [
        r"\bsql\b",
        r"\bnosql\b",
        r"\bdatabase\b",
        r"\bdbms\b",
        r"\brdbms\b",
        r"\bnormalization\b",
        r"\bacid\b",
        r"\bjoin\b",
        r"\bprimary key\b",
        r"\bforeign key\b",
        r"\bindex(?:ing)?\b",
        r"\bmongodb\b",
        r"\bpostgresql\b",
        r"\bmysql\b",
        r"\btransaction\b",
        r"డేటాబేస్",
        r"నార్మలైజేషన్",
    ],
    "AI, ML & Data Science": [
        r"\bmachine learning\b",
        r"\bdeep learning\b",
        r"\bneural network\b",
        r"\btransformer\b",
        r"\bllm\b",
        r"\bnlp\b",
        r"\boverfitting\b",
        r"\bunderfitting\b",
        r"\bgradient descent\b",
        r"\bclassification\b",
        r"\bregression\b",
        r"\bclustering\b",
        r"\bpytorch\b",
        r"\btensorflow\b",
        r"\bscikit[\s\-]?learn\b",
        r"\bpandas\b",
        r"\bnumpy\b",
        r"\bdata science\b",
        r"\bmodel training\b",
        r"\binference\b",
        r"మెషీన్ లెర్నింగ్",
        r"న్యూరల్ నెట్",
        r"ఓవర్‌ఫిట్టింగ్",
    ],
    "Web & API Development": [
        r"\bhtml\b",
        r"\bcss\b",
        r"\breact\b",
        r"\bnode\.?js\b",
        r"\bexpress\b",
        r"\bdjango\b",
        r"\bflask\b",
        r"\bfastapi\b",
        r"\brest\s*api\b",
        r"\bgraphql\b",
        r"\bhttp\b",
        r"\bhttps\b",
        r"\bjson\b",
        r"\bfrontend\b",
        r"\bbackend\b",
        r"\bmicroservice\b",
        r"\bwebsocket\b",
        r"\bauthentication\b",
        r"\bjwt\b",
    ],
    "OS, Systems & Networking": [
        r"\boperating system\b",
        r"\bprocess\b",
        r"\bthread\b",
        r"\bconcurrency\b",
        r"\bdeadlock\b",
        r"\bmutex\b",
        r"\bsemaphore\b",
        r"\bvirtual memory\b",
        r"\bpaging\b",
        r"\bscheduling\b",
        r"\blinux\b",
        r"\bbash\b",
        r"\btcp/ip\b",
        r"\budp\b",
        r"\bdns\b",
        r"\bosi model\b",
        r"\bsocket\b",
        r"\bfirewall\b",
        r"\bcompiler\b",
        r"ఆపరేటింగ్ సిస్టమ్",
        r"నెట్‌వర్క్",
    ],
    "Cloud, DevOps & MLOps": [
        r"\bdocker\b",
        r"\bkubernetes\b",
        r"\bcontainer\b",
        r"\bci/cd\b",
        r"\bgit\b",
        r"\bgithub\b",
        r"\baws\b",
        r"\bazure\b",
        r"\bgcp\b",
        r"\bcloud\b",
        r"\bterraform\b",
        r"\btriton\b",
        r"\bdevops\b",
        r"\bmlops\b",
        r"\bdeploy(?:ment)?\b",
    ],
    "Software Engineering & Testing": [
        r"\bdesign pattern\b",
        r"\bsolid\b",
        r"\bunit test\b",
        r"\bpytest\b",
        r"\bdebugging\b",
        r"\brefactor(?:ing)?\b",
        r"\barchitecture\b",
        r"\bclean code\b",
        r"\bsdlc\b",
        r"\bagile\b",
        r"\bmock(?:ing)?\b",
        r"\bversion control\b",
    ],
    "Security & Cryptography": [
        r"\bencryption\b",
        r"\bdecryption\b",
        r"\bhash(?:ing)?\b",
        r"\bcybersecurity\b",
        r"\bsql injection\b",
        r"\bxss\b",
        r"\bcsrf\b",
        r"\bssl\b",
        r"\btls\b",
        r"\boauth\b",
        r"\bpublic key\b",
    ],
    "CS Math & Theory": [
        r"\bprobability\b",
        r"\bstatistics\b",
        r"\bmatrix\b",
        r"\blinear algebra\b",
        r"\bcalculus\b",
        r"\bdiscrete math\b",
        r"\bautomata\b",
        r"\bturing machine\b",
        r"\bboolean algebra\b",
        r"\bset theory\b",
        r"\bentropy\b",
    ],
}

COMPILED_TOPIC_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    topic: [re.compile(pat, re.IGNORECASE) for pat in patterns]
    for topic, patterns in TOPIC_PATTERNS.items()
}


def compute_length_stats(values: list[int]) -> dict[str, float | int]:
    """Compute descriptive statistics for a list of non-negative lengths."""
    if not values:
        return {
            "count": 0,
            "min": 0,
            "max": 0,
            "mean": 0.0,
            "median": 0.0,
            "std": 0.0,
            "p10": 0.0,
            "p25": 0.0,
            "p75": 0.0,
            "p90": 0.0,
        }
    arr = np.asarray(values, dtype=np.float64)
    return {
        "count": int(arr.size),
        "min": int(np.min(arr)),
        "max": int(np.max(arr)),
        "mean": round(float(np.mean(arr)), 2),
        "median": round(float(np.median(arr)), 2),
        "std": round(float(np.std(arr)), 2),
        "p10": round(float(np.percentile(arr, 10)), 2),
        "p25": round(float(np.percentile(arr, 25)), 2),
        "p75": round(float(np.percentile(arr, 75)), 2),
        "p90": round(float(np.percentile(arr, 90)), 2),
    }


def classify_record_topics(prompt: str, completion: str) -> tuple[str, list[str]]:
    """Classify a record into CS/engineering domains using transparent regex matching.

    Returns (primary_topic, matched_topics). Prompt matches carry 2x weight over
    completion matches when selecting the primary topic.
    """
    scores: dict[str, int] = {}
    for topic, patterns in COMPILED_TOPIC_PATTERNS.items():
        p_hits = sum(1 for pat in patterns if pat.search(prompt))
        c_hits = sum(1 for pat in patterns if pat.search(completion))
        total_score = p_hits * 2 + c_hits
        if total_score > 0:
            scores[topic] = total_score

    if not scores:
        return "Other / General Tech", ["Other / General Tech"]

    matched = sorted(scores.keys(), key=lambda t: (-scores[t], t))
    return matched[0], matched


def _length_bucket(char_len: int) -> str:
    """Assign completion character length into interpretable size bands."""
    if char_len == 0:
        return "0 (empty)"
    if char_len < 500:
        return "1-499 (very short)"
    if char_len < 1500:
        return "500-1499 (concise)"
    if char_len < 3000:
        return "1500-2999 (moderate)"
    if char_len < 4500:
        return "3000-4499 (detailed)"
    if char_len < 6000:
        return "4500-5999 (long)"
    return "6000+ (excessively long)"


def _analyze_metadata(records: list[DatasetRecord]) -> dict[str, Any]:
    """Summarize metadata fields without biasing the core content comparison."""
    total = len(records)
    if total == 0:
        return {
            "records_with_extra_metadata": 0,
            "records_with_extra_metadata_rate": 0.0,
            "avg_extra_metadata_fields": 0.0,
            "extra_field_counts": {},
            "persona_domain_distribution": {},
            "checklist_score_summary": None,
        }

    extra_counts = [len(r.metadata) for r in records]
    with_extra = sum(1 for c in extra_counts if c > 0)
    extra_field_freq: Counter[str] = Counter()
    persona_domains: Counter[str] = Counter()
    checklist_ratios: list[float] = []
    checklist_totals: list[float] = []
    checklist_maxes: list[float] = []

    for r in records:
        for k, v in r.metadata.items():
            if v is not None and (not isinstance(v, str) or v.strip()):
                extra_field_freq[k] += 1

        persona = r.metadata.get("persona_injection")
        if isinstance(persona, str) and persona.strip():
            m = re.search(r"from a ([a-zA-Z0-9_\- ]+) domain", persona)
            persona_domains[m.group(1).strip() if m else "unspecified"] += 1

        c_tot = r.metadata.get("checklist_total_score")
        c_max = r.metadata.get("checklist_max_score")
        if isinstance(c_tot, (int, float)) and isinstance(c_max, (int, float)) and c_max > 0:
            checklist_totals.append(float(c_tot))
            checklist_maxes.append(float(c_max))
            checklist_ratios.append(float(c_tot) / float(c_max))

    checklist_summary = None
    if checklist_ratios:
        checklist_summary = {
            "records_with_checklist": len(checklist_ratios),
            "mean_score": round(float(np.mean(checklist_totals)), 2),
            "mean_max_score": round(float(np.mean(checklist_maxes)), 2),
            "mean_ratio": round(float(np.mean(checklist_ratios)), 4),
            "full_score_count": sum(1 for x in checklist_ratios if x >= 0.9999),
        }

    return {
        "records_with_extra_metadata": with_extra,
        "records_with_extra_metadata_rate": round(with_extra / total, 4),
        "avg_extra_metadata_fields": round(sum(extra_counts) / total, 2),
        "extra_field_counts": dict(extra_field_freq.most_common()),
        "persona_domain_distribution": dict(persona_domains.most_common()),
        "checklist_score_summary": checklist_summary,
    }


def compute_dataset_statistics(load_result: LoadResult) -> dict[str, Any]:
    """Compute comprehensive inspection statistics for a loaded JSONL dataset."""
    records = load_result.records
    n_valid = load_result.valid_json_records

    missing_prompts = sum(1 for r in records if r.prompt_missing_or_empty)
    missing_completions = sum(1 for r in records if r.completion_missing_or_empty)

    prompt_char_lens = [len(r.prompt) for r in records]
    completion_char_lens = [len(r.completion) for r in records]
    prompt_word_lens = [len(r.prompt.split()) for r in records]
    completion_word_lens = [len(r.completion.split()) for r in records]

    bucket_counts: Counter[str] = Counter(_length_bucket(c) for c in completion_char_lens)
    primary_topics: Counter[str] = Counter()
    multi_topics: Counter[str] = Counter()

    for r in records:
        primary, matched = classify_record_topics(r.prompt, r.completion)
        primary_topics[primary] += 1
        for m in matched:
            multi_topics[m] += 1

    # Compute Shannon entropy across defined taxonomy topics (normalized to [0, 1]).
    taxonomy_topics = list(TOPIC_PATTERNS.keys())
    covered_taxonomy_topics = sum(1 for t in taxonomy_topics if primary_topics[t] > 0)
    total_primary_in_taxonomy = sum(primary_topics[t] for t in taxonomy_topics)
    normalized_entropy = 0.0
    if total_primary_in_taxonomy > 0 and len(taxonomy_topics) > 1:
        entropy = 0.0
        for t in taxonomy_topics:
            count = primary_topics[t]
            if count > 0:
                p = count / total_primary_in_taxonomy
                entropy -= p * math.log2(p)
        normalized_entropy = entropy / math.log2(len(taxonomy_topics))

    return {
        "dataset_name": load_result.dataset_name,
        "file_path": str(load_result.file_path),
        "record_counts": {
            "total_lines": load_result.total_lines,
            "valid_json_records": n_valid,
            "invalid_json_records": load_result.invalid_json_records,
            "valid_json_rate": round(n_valid / load_result.total_lines, 4)
            if load_result.total_lines
            else 0.0,
            "missing_or_empty_prompts": missing_prompts,
            "missing_or_empty_completions": missing_completions,
            "non_empty_prompt_rate": round((n_valid - missing_prompts) / n_valid, 4)
            if n_valid
            else 0.0,
            "non_empty_completion_rate": round(
                (n_valid - missing_completions) / n_valid, 4
            )
            if n_valid
            else 0.0,
            "parse_errors": load_result.parse_errors[:25],
        },
        "schema_and_fields": {
            "prompt_fields_detected": load_result.prompt_field_counts,
            "completion_fields_detected": load_result.completion_field_counts,
            "all_fields": load_result.field_schema,
        },
        "length_statistics": {
            "prompt_chars": compute_length_stats(prompt_char_lens),
            "prompt_words": compute_length_stats(prompt_word_lens),
            "completion_chars": compute_length_stats(completion_char_lens),
            "completion_words": compute_length_stats(completion_word_lens),
            "completion_length_buckets": dict(bucket_counts),
        },
        "topic_distribution": {
            "taxonomy_topic_count": len(taxonomy_topics),
            "covered_taxonomy_topics": covered_taxonomy_topics,
            "normalized_topic_entropy": round(normalized_entropy, 4),
            "primary_topic_counts": dict(primary_topics.most_common()),
            "multi_label_topic_counts": dict(multi_topics.most_common()),
        },
        "metadata_analysis": _analyze_metadata(records),
    }
