#!/usr/bin/env python3
"""Reference CLI runner for llm-triage tasks (triage, patch, summary).

Usage:
    python3 -m runner.run_task <task> <input.json>
    python3 runner/run_task.py <task> <input.json>
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

# Support direct execution (`python3 runner/run_task.py`) as well as `-m runner.run_task`.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from runner.ollama_client import (
    DEFAULT_BASE_URL,
    DEFAULT_CONNECT_TIMEOUT,
    DEFAULT_MODEL,
    DEFAULT_READ_TIMEOUT,
    BackendProtocolError,
    BackendUnavailableError,
    EndpointMode,
    OllamaClient,
)
from runner.prompt_registry import DEFAULT_TASKS_DIR, VALID_TASKS, load_task, render_prompt
from runner.validators import validate_envelope, validate_task_output

DEFAULT_NUM_CTX = 4096
DEFAULT_ENDPOINT_MODE: EndpointMode = "openai_compat"
CONTEXT_WARN_RATIO = 0.90


def _log_stderr(message: str) -> None:
    print(message, file=sys.stderr)


def _build_envelope(
    *,
    task: str,
    prompt_version: str,
    model: str,
    status: str,
    latency_ms: int,
    output: dict[str, Any] | None,
    errors: list[str],
    prompt_eval_count: int | None = None,
    eval_count: int | None = None,
) -> dict[str, Any]:
    envelope: dict[str, Any] = {
        "schema_version": "0.1",
        "task": task.upper(),
        "prompt_version": prompt_version,
        "model": model,
        "backend": "LOCAL",
        "status": status,
        "latency_ms": max(0, int(latency_ms)),
        "output": output,
        "errors": errors,
    }
    if prompt_eval_count is not None:
        envelope["prompt_eval_count"] = prompt_eval_count
    if eval_count is not None:
        envelope["eval_count"] = eval_count
    return envelope


def run_task(
    task: str,
    raw_input: dict[str, Any],
    *,
    client: OllamaClient | None = None,
    tasks_dir: Path = DEFAULT_TASKS_DIR,
    model: str = DEFAULT_MODEL,
    base_url: str = DEFAULT_BASE_URL,
    endpoint_mode: EndpointMode = DEFAULT_ENDPOINT_MODE,
    num_ctx: int = DEFAULT_NUM_CTX,
    connect_timeout: float = DEFAULT_CONNECT_TIMEOUT,
    read_timeout: float = DEFAULT_READ_TIMEOUT,
    schema_override: Path | None = None,
    prompt_version_override: str | None = None,
    token_factory=None,
) -> tuple[dict[str, Any], int]:
    """Execute one task and return (validated_envelope, exit_code)."""
    task_def = load_task(
        task,
        tasks_dir=tasks_dir,
        schema_override=schema_override,
        prompt_version_override=prompt_version_override,
    )
    rendered = render_prompt(task_def, raw_input, token_factory=token_factory)

    active_client = client or OllamaClient(
        base_url=base_url,
        model=model,
        endpoint_mode=endpoint_mode,
        connect_timeout=connect_timeout,
        read_timeout=read_timeout,
    )
    active_model = active_client.model
    finding_id = str(raw_input.get("finding_id", "-"))

    started = time.monotonic()
    try:
        call_result = active_client.chat_json(
            task=task_def.task,
            system_prompt=rendered.system,
            user_prompt=rendered.user,
            output_schema=task_def.output_schema,
            temperature=float(task_def.config["temperature"]),
            num_predict=int(task_def.config["num_predict"]),
            seed=task_def.config.get("seed"),
        )
    except BackendUnavailableError as exc:
        latency_ms = int((time.monotonic() - started) * 1000)
        envelope = _build_envelope(
            task=task_def.task,
            prompt_version=task_def.prompt_version,
            model=active_model,
            status="DEFERRED",
            latency_ms=latency_ms,
            output=None,
            errors=[str(exc)],
        )
        _finalize_and_log(envelope, task_def.envelope_schema, finding_id)
        return envelope, 0
    except BackendProtocolError as exc:
        latency_ms = int((time.monotonic() - started) * 1000)
        envelope = _build_envelope(
            task=task_def.task,
            prompt_version=task_def.prompt_version,
            model=active_model,
            status="ERROR",
            latency_ms=latency_ms,
            output=None,
            errors=[str(exc)],
        )
        _finalize_and_log(envelope, task_def.envelope_schema, finding_id)
        return envelope, 1

    if (
        call_result.prompt_eval_count is not None
        and num_ctx > 0
        and call_result.prompt_eval_count > CONTEXT_WARN_RATIO * num_ctx
    ):
        _log_stderr(
            f"WARNING: task={task_def.task.upper()} id={finding_id} "
            f"prompt_eval_count={call_result.prompt_eval_count} exceeds 90% of "
            f"num_ctx={num_ctx} (possible silent truncation)"
        )

    try:
        parsed_output = json.loads(call_result.raw_content)
    except json.JSONDecodeError:
        envelope = _build_envelope(
            task=task_def.task,
            prompt_version=task_def.prompt_version,
            model=active_model,
            status="INVALID_OUTPUT",
            latency_ms=call_result.latency_ms,
            prompt_eval_count=call_result.prompt_eval_count,
            eval_count=call_result.eval_count,
            output=None,
            errors=["model output is not valid JSON"],
        )
        _finalize_and_log(envelope, task_def.envelope_schema, finding_id)
        return envelope, 2

    validation_errors = validate_task_output(task_def, parsed_output, raw_input)
    if validation_errors:
        envelope = _build_envelope(
            task=task_def.task,
            prompt_version=task_def.prompt_version,
            model=active_model,
            status="INVALID_OUTPUT",
            latency_ms=call_result.latency_ms,
            prompt_eval_count=call_result.prompt_eval_count,
            eval_count=call_result.eval_count,
            output=None,
            errors=validation_errors,
        )
        _finalize_and_log(envelope, task_def.envelope_schema, finding_id)
        return envelope, 2

    envelope = _build_envelope(
        task=task_def.task,
        prompt_version=task_def.prompt_version,
        model=active_model,
        status="OK",
        latency_ms=call_result.latency_ms,
        prompt_eval_count=call_result.prompt_eval_count,
        eval_count=call_result.eval_count,
        output=parsed_output,
        errors=[],
    )
    _finalize_and_log(envelope, task_def.envelope_schema, finding_id)
    return envelope, 0


def _finalize_and_log(
    envelope: dict[str, Any], envelope_schema: dict[str, Any], finding_id: str
) -> None:
    env_errors = validate_envelope(envelope, envelope_schema)
    if env_errors:
        raise RuntimeError(f"Generated invalid envelope: {'; '.join(env_errors)}")
    # AGENTS.md rule 11: log ids, task, status and latency only.
    _log_stderr(
        f"task={envelope['task']} id={finding_id} status={envelope['status']} "
        f"latency_ms={envelope['latency_ms']}"
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a single llm-triage task and emit a validated result envelope."
    )
    parser.add_argument("task", choices=VALID_TASKS, help="Task name")
    parser.add_argument("input_json", type=Path, help="Path to input JSON file")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Ollama model name")
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help="Ollama base URL (default: http://127.0.0.1:11434)",
    )
    parser.add_argument(
        "--endpoint",
        choices=("openai_compat", "ollama_chat"),
        default=DEFAULT_ENDPOINT_MODE,
        help="Ollama API endpoint mode",
    )
    parser.add_argument(
        "--num-ctx",
        type=int,
        default=DEFAULT_NUM_CTX,
        help="Configured model context length for 90%% overflow warning",
    )
    parser.add_argument(
        "--connect-timeout",
        type=float,
        default=DEFAULT_CONNECT_TIMEOUT,
        help="HTTP connect timeout in seconds",
    )
    parser.add_argument(
        "--read-timeout",
        type=float,
        default=DEFAULT_READ_TIMEOUT,
        help="HTTP read timeout in seconds",
    )
    parser.add_argument(
        "--schema",
        type=Path,
        default=None,
        help="Optional override path for task output JSON schema",
    )
    parser.add_argument(
        "--prompt-version",
        default=None,
        help="Optional override for prompt version (e.g. v1)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    raw_input = json.loads(args.input_json.read_text(encoding="utf-8"))
    envelope, exit_code = run_task(
        args.task,
        raw_input,
        model=args.model,
        base_url=args.base_url,
        endpoint_mode=args.endpoint,
        num_ctx=args.num_ctx,
        connect_timeout=args.connect_timeout,
        read_timeout=args.read_timeout,
        schema_override=args.schema,
        prompt_version_override=args.prompt_version,
    )
    print(json.dumps(envelope, indent=2, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
