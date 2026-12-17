"""Prompt and schema registry with per-request random delimiter isolation."""

from __future__ import annotations

import json
import re
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

DEFAULT_TASKS_DIR = Path(__file__).resolve().parent.parent / "tasks"
SYSTEM_MARKER = "<!-- SYSTEM -->"
USER_MARKER = "<!-- USER -->"
PLACEHOLDER_RE = re.compile(r"\{\{([a-z0-9_]+)\}\}")

VALID_TASKS = ("triage", "patch", "summary")
STRIPPED_INPUT_KEYS = frozenset({"label", "tags"})

UNTRUSTED_KEYS: dict[str, frozenset[str]] = {
    "triage": frozenset({"rule_id", "file", "line", "description", "code_snippet"}),
    "patch": frozenset(
        {"rule_id", "file", "line", "description", "triage_reasoning", "code_snippet"}
    ),
    "summary": frozenset({"repo", "branch", "triage_results_json"}),
}


@dataclass(frozen=True)
class TaskDefinition:
    task: str
    config: dict[str, Any]
    prompt_version: str
    system_template: str
    user_template: str
    output_schema: dict[str, Any]
    envelope_schema: dict[str, Any]


@dataclass(frozen=True)
class RenderedPrompt:
    system: str
    user: str
    delim_open: str
    delim_close: str


def split_prompt_sections(prompt_text: str) -> tuple[str, str]:
    """Split a prompt file into non-empty SYSTEM and USER sections."""
    sys_idx = prompt_text.find(SYSTEM_MARKER)
    user_idx = prompt_text.find(USER_MARKER)
    if sys_idx == -1 or user_idx == -1 or user_idx < sys_idx:
        raise ValueError(
            f"Prompt file must contain {SYSTEM_MARKER} followed by {USER_MARKER}."
        )
    system_section = prompt_text[sys_idx + len(SYSTEM_MARKER) : user_idx].strip()
    user_section = prompt_text[user_idx + len(USER_MARKER) :].strip()
    if not system_section:
        raise ValueError("SYSTEM prompt section must not be empty.")
    if not user_section:
        raise ValueError("USER prompt section must not be empty.")
    return system_section, user_section


def load_task(
    task: str,
    tasks_dir: Path = DEFAULT_TASKS_DIR,
    schema_override: Path | None = None,
    prompt_version_override: str | None = None,
) -> TaskDefinition:
    """Load task config, prompt templates, task output schema, and envelope schema."""
    if task not in VALID_TASKS:
        raise ValueError(f"Unsupported task '{task}'. Expected one of {VALID_TASKS}.")

    task_dir = tasks_dir / task
    config = json.loads((task_dir / "config.json").read_text(encoding="utf-8"))
    prompt_version = prompt_version_override or config["prompt_version"]

    prompt_path = task_dir / f"prompt_{prompt_version}.md"
    system_template, user_template = split_prompt_sections(
        prompt_path.read_text(encoding="utf-8")
    )

    schema_path = schema_override or (task_dir / "output.schema.json")
    output_schema = json.loads(schema_path.read_text(encoding="utf-8"))
    envelope_schema = json.loads(
        (tasks_dir / "envelope.schema.json").read_text(encoding="utf-8")
    )

    return TaskDefinition(
        task=task,
        config=config,
        prompt_version=prompt_version,
        system_template=system_template,
        user_template=user_template,
        output_schema=output_schema,
        envelope_schema=envelope_schema,
    )


def generate_delimiters(
    untrusted_values: Iterable[str],
    token_factory: Callable[[], str] | None = None,
    max_attempts: int = 64,
) -> tuple[str, str]:
    """Generate per-request random delimiters that do not collide with untrusted text."""
    values = [v for v in untrusted_values if v]
    factory = token_factory or (lambda: secrets.token_hex(4))

    for _ in range(max_attempts):
        token = factory()
        delim_open = f"<<DATA_{token}>>"
        delim_close = f"<<END_{token}>>"
        if not any(
            (delim_open in val or delim_close in val or token in val) for val in values
        ):
            return delim_open, delim_close

    raise RuntimeError("Failed to generate collision-free delimiters.")


def _stringify_value(key: str, value: Any) -> str:
    if value is None:
        return "none" if key == "cwe" else ""
    if key == "triage_results_json" and not isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def sanitize_input(raw_input: dict[str, Any]) -> dict[str, Any]:
    """Return a shallow copy with ground-truth labels and test metadata removed."""
    return {k: v for k, v in raw_input.items() if k not in STRIPPED_INPUT_KEYS}


def render_prompt(
    task_def: TaskDefinition,
    raw_input: dict[str, Any],
    token_factory: Callable[[], str] | None = None,
) -> RenderedPrompt:
    """Render system and user prompts with single-pass placeholder substitution."""
    cleaned = sanitize_input(raw_input)
    required_keys = {
        match.group(1) for match in PLACEHOLDER_RE.finditer(task_def.user_template)
    } - {"delim_open", "delim_close"}

    missing = sorted(k for k in required_keys if k not in cleaned)
    if missing:
        raise ValueError(
            f"Missing required input fields for task '{task_def.task}': {', '.join(missing)}"
        )

    string_values = {k: _stringify_value(k, cleaned[k]) for k in required_keys}
    untrusted_keys = UNTRUSTED_KEYS[task_def.task]
    untrusted_texts = [
        string_values[k] for k in untrusted_keys if k in string_values
    ]
    delim_open, delim_close = generate_delimiters(
        untrusted_texts, token_factory=token_factory
    )

    substitutions = {
        **string_values,
        "delim_open": delim_open,
        "delim_close": delim_close,
    }

    def _replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in substitutions:
            raise ValueError(f"Unknown placeholder '{{{{{name}}}}}' in prompt template.")
        return substitutions[name]

    rendered_user = PLACEHOLDER_RE.sub(_replace, task_def.user_template)
    rendered_system = task_def.system_template.strip()
    if not rendered_system:
        raise ValueError("Rendered SYSTEM prompt must not be empty.")

    return RenderedPrompt(
        system=rendered_system,
        user=rendered_user,
        delim_open=delim_open,
        delim_close=delim_close,
    )
