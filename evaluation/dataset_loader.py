"""Safe UTF-8 JSONL dataset loader with schema discovery and error tracking."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Candidate keys checked in priority order so datasets with differing schemas
# (e.g. enhanced_prompt vs prompt vs instruction) can be evaluated identically.
PROMPT_FIELD_CANDIDATES: tuple[str, ...] = (
    "enhanced_prompt",
    "prompt",
    "instruction",
    "question",
    "user_prompt",
    "input",
    "query",
)

COMPLETION_FIELD_CANDIDATES: tuple[str, ...] = (
    "enhanced_completion",
    "completion",
    "response",
    "output",
    "answer",
    "assistant_response",
    "target",
)


@dataclass
class DatasetRecord:
    """Normalized representation of a single valid JSONL record."""

    line_number: int
    raw_record: dict[str, Any]
    prompt: str
    completion: str
    prompt_field: str | None
    completion_field: str | None
    prompt_missing_or_empty: bool
    completion_missing_or_empty: bool
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class LoadResult:
    """Result of loading a JSONL dataset without discarding invalid lines."""

    dataset_name: str
    file_path: Path
    total_lines: int
    valid_json_records: int
    invalid_json_records: int
    parse_errors: list[dict[str, Any]]
    records: list[DatasetRecord]
    field_schema: dict[str, dict[str, Any]]
    prompt_field_counts: dict[str, int]
    completion_field_counts: dict[str, int]


def discover_dataset_file(directory: Path) -> Path:
    """Discover the JSONL dataset file inside a directory without hardcoding its name."""
    if not directory.exists() or not directory.is_dir():
        raise FileNotFoundError(f"Dataset directory does not exist: {directory}")

    jsonl_files = sorted(directory.glob("*.jsonl"))
    if not jsonl_files:
        raise FileNotFoundError(f"No .jsonl files found in directory: {directory}")

    if len(jsonl_files) > 1:
        logger.warning(
            "Multiple .jsonl files found in %s; using %s",
            directory,
            jsonl_files[0].name,
        )
    return jsonl_files[0]


def _resolve_text_field(
    raw: dict[str, Any], candidates: tuple[str, ...]
) -> tuple[str | None, str, bool]:
    """Resolve a prompt or completion field safely from a record dictionary.

    Returns (resolved_key, text_value, is_missing_or_empty).
    """
    for key in candidates:
        if key in raw:
            val = raw[key]
            if val is None:
                return key, "", True
            text = val if isinstance(val, str) else str(val)
            is_empty = len(text.strip()) == 0
            return key, text, is_empty
    return None, "", True


def load_jsonl_dataset(file_path: Path, dataset_name: str) -> LoadResult:
    """Load a UTF-8 JSONL dataset line-by-line, handling malformed lines safely."""
    if not file_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")

    total_lines = 0
    valid_json_records = 0
    invalid_json_records = 0
    parse_errors: list[dict[str, Any]] = []
    records: list[DatasetRecord] = []
    field_schema: dict[str, dict[str, Any]] = {}
    prompt_field_counts: dict[str, int] = {}
    completion_field_counts: dict[str, int] = {}

    with file_path.open("r", encoding="utf-8", errors="strict") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            total_lines += 1
            stripped = raw_line.strip()
            if not stripped:
                invalid_json_records += 1
                msg = "Blank/empty line in JSONL file"
                parse_errors.append(
                    {"line_number": line_number, "error": msg, "preview": ""}
                )
                logger.warning("[%s] Line %d: %s", dataset_name, line_number, msg)
                continue

            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError as exc:
                invalid_json_records += 1
                msg = f"JSONDecodeError: {exc.msg} (pos {exc.pos})"
                parse_errors.append(
                    {
                        "line_number": line_number,
                        "error": msg,
                        "preview": stripped[:120],
                    }
                )
                logger.warning("[%s] Line %d: %s", dataset_name, line_number, msg)
                continue

            if not isinstance(parsed, dict):
                invalid_json_records += 1
                msg = f"Expected JSON object (dict), got {type(parsed).__name__}"
                parse_errors.append(
                    {
                        "line_number": line_number,
                        "error": msg,
                        "preview": stripped[:120],
                    }
                )
                logger.warning("[%s] Line %d: %s", dataset_name, line_number, msg)
                continue

            valid_json_records += 1

            # Record schema statistics across all observed keys.
            for key, value in parsed.items():
                entry = field_schema.setdefault(
                    key,
                    {"present_count": 0, "non_empty_count": 0, "types": {}},
                )
                entry["present_count"] += 1
                type_name = type(value).__name__
                entry["types"][type_name] = entry["types"].get(type_name, 0) + 1
                if value is not None and (
                    not isinstance(value, str) or len(value.strip()) > 0
                ):
                    entry["non_empty_count"] += 1

            p_key, p_text, p_empty = _resolve_text_field(parsed, PROMPT_FIELD_CANDIDATES)
            c_key, c_text, c_empty = _resolve_text_field(
                parsed, COMPLETION_FIELD_CANDIDATES
            )

            if p_key:
                prompt_field_counts[p_key] = prompt_field_counts.get(p_key, 0) + 1
            if c_key:
                completion_field_counts[c_key] = (
                    completion_field_counts.get(c_key, 0) + 1
                )

            excluded = {k for k in (p_key, c_key) if k is not None}
            metadata = {k: v for k, v in parsed.items() if k not in excluded}

            records.append(
                DatasetRecord(
                    line_number=line_number,
                    raw_record=parsed,
                    prompt=p_text,
                    completion=c_text,
                    prompt_field=p_key,
                    completion_field=c_key,
                    prompt_missing_or_empty=p_empty,
                    completion_missing_or_empty=c_empty,
                    metadata=metadata,
                )
            )

    return LoadResult(
        dataset_name=dataset_name,
        file_path=file_path,
        total_lines=total_lines,
        valid_json_records=valid_json_records,
        invalid_json_records=invalid_json_records,
        parse_errors=parse_errors,
        records=records,
        field_schema=field_schema,
        prompt_field_counts=prompt_field_counts,
        completion_field_counts=completion_field_counts,
    )
