"""JSON Schema and semantic validators for LLM task outputs and envelopes."""

from __future__ import annotations

import json
import re
from typing import Any

from jsonschema import Draft202012Validator

from .prompt_registry import TaskDefinition

CWE_RE = re.compile(r"^CWE-[0-9]{1,5}$")
VALID_VERDICTS = frozenset({"TRUE_POSITIVE", "FALSE_POSITIVE", "NEEDS_REVIEW"})
VALID_SEVERITIES = frozenset({"INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"})


def _schema_errors(instance: Any, schema: dict[str, Any], prefix: str) -> list[str]:
    validator = Draft202012Validator(schema)
    errors: list[str] = []
    for err in sorted(validator.iter_errors(instance), key=lambda e: list(e.path)):
        path = ".".join(str(part) for part in err.path) or "<root>"
        errors.append(f"{prefix} violation at {path}: {err.validator} constraint failed")
    return errors


def validate_envelope(envelope: dict[str, Any], envelope_schema: dict[str, Any]) -> list[str]:
    """Validate a result envelope against tasks/envelope.schema.json."""
    return _schema_errors(envelope, envelope_schema, prefix="envelope")


def validate_task_output(
    task_def: TaskDefinition,
    parsed_output: Any,
    raw_input: dict[str, Any],
) -> list[str]:
    """Run JSON Schema validation followed by task-specific semantic checks."""
    errors = _schema_errors(parsed_output, task_def.output_schema, prefix="schema")
    if not isinstance(parsed_output, dict):
        return errors

    task = task_def.task
    if task == "triage":
        errors.extend(_validate_triage_semantics(parsed_output, raw_input))
    elif task == "patch":
        errors.extend(_validate_patch_semantics(parsed_output, raw_input))
    elif task == "summary":
        errors.extend(_validate_summary_semantics(parsed_output, raw_input))
    return errors


def _validate_triage_semantics(
    output: dict[str, Any], raw_input: dict[str, Any]
) -> list[str]:
    errors: list[str] = []
    expected_id = str(raw_input.get("finding_id", ""))
    if output.get("finding_id") != expected_id:
        errors.append("semantic: finding_id does not match input finding_id")

    if output.get("verdict") not in VALID_VERDICTS:
        errors.append("semantic: verdict is not a valid enum value")

    if output.get("adjusted_severity") not in VALID_SEVERITIES:
        errors.append("semantic: adjusted_severity is not a valid enum value")

    confidence = output.get("confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        errors.append("semantic: confidence must be a number")
    elif not (0.0 <= float(confidence) <= 1.0):
        errors.append("semantic: confidence must be between 0.0 and 1.0")

    cwe = output.get("cwe")
    if cwe is not None and (not isinstance(cwe, str) or not CWE_RE.match(cwe)):
        errors.append("semantic: cwe must be null or match ^CWE-[0-9]{1,5}$")

    return errors


def _validate_patch_semantics(
    output: dict[str, Any], raw_input: dict[str, Any]
) -> list[str]:
    errors: list[str] = []
    expected_id = str(raw_input.get("finding_id", ""))
    if output.get("finding_id") != expected_id:
        errors.append("semantic: finding_id does not match input finding_id")

    can_fix = output.get("can_fix")
    edits = output.get("edits")
    if not isinstance(can_fix, bool) or not isinstance(edits, list):
        return errors

    if not can_fix and len(edits) > 0:
        errors.append("semantic: edits must be empty when can_fix is false")
    if can_fix and len(edits) == 0:
        errors.append("semantic: edits must not be empty when can_fix is true")

    win_start = raw_input.get("start_line")
    win_end = raw_input.get("end_line")
    ranges: list[tuple[int, int]] = []

    for idx, edit in enumerate(edits):
        if not isinstance(edit, dict):
            continue
        s = edit.get("start_line")
        e = edit.get("end_line")
        if (
            isinstance(s, bool)
            or isinstance(e, bool)
            or not isinstance(s, int)
            or not isinstance(e, int)
        ):
            continue
        if s > e:
            errors.append(f"semantic: edit[{idx}] has start_line > end_line")
        if isinstance(win_start, int) and isinstance(win_end, int):
            if s < win_start or e > win_end:
                errors.append(
                    f"semantic: edit[{idx}] line range lies outside shown window"
                )
        ranges.append((s, e))

    sorted_ranges = sorted(ranges)
    for prev, curr in zip(sorted_ranges, sorted_ranges[1:]):
        if curr[0] <= prev[1]:
            errors.append("semantic: edits must not overlap")
            break

    return errors


def _validate_summary_semantics(
    output: dict[str, Any], raw_input: dict[str, Any]
) -> list[str]:
    errors: list[str] = []
    highlights = output.get("highlights")
    if not isinstance(highlights, list):
        return errors

    raw_results = raw_input.get("triage_results_json")
    parsed_results: Any = raw_results
    if isinstance(raw_results, str):
        try:
            parsed_results = json.loads(raw_results)
        except json.JSONDecodeError:
            parsed_results = None

    if isinstance(parsed_results, list):
        known_ids = {
            str(item["finding_id"])
            for item in parsed_results
            if isinstance(item, dict) and "finding_id" in item
        }
        unknown = [h for h in highlights if h not in known_ids]
        if unknown:
            errors.append("semantic: highlights contains finding_id not present in input")

    return errors
