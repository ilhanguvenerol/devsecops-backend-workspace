# llm-triage

Local LLM triage for the CENG 495 DevSecOps platform (WP6). Task-based prompts, JSON-schema-constrained outputs, a reference runner and a local test suite. Lives inside `devsecops-backend-workspace` (branch `llm`). Agents: read `../AGENTS.md` first.

## Design in short
- One prompt per task instead of one global system prompt. Tasks: `triage`, `patch`, `summary`.
- `triage` is short and runs for every finding. `patch` runs only for confirmed findings. `summary` runs once per scan.
- The model proposes, policy decides. No LLM schema has a merge-blocking field.
- The patch task returns line edits, not a diff. A 7B model miscounts diff hunk headers; the runner builds the unified diff from the edits and verifies it with `git apply --check`.
- Everything derived from a repository, and everything an earlier model run produced, is untrusted and is placed inside random per-request delimiters.
- Result envelope (`tasks/envelope.schema.json`) carries `status` (`OK`, `INVALID_OUTPUT`, `DEFERRED`, `ERROR`), model, prompt version, backend and timing. The LLM never writes these fields.
- All JSON enum values are UPPER_SNAKE_CASE so they map onto Java enums.

## Layout
See `../AGENTS.md` section 6. Backend contract: `docs/backend-integration.md`.

## Prompt placeholders

| Task | Placeholder | Source | Trust |
|---|---|---|---|
| triage | finding_id, tool, severity, start_line, end_line | pipeline (runner-computed window bounds) | trusted |
| triage | rule_id, file, line, description, code_snippet | scanner / repository | untrusted (inside delimiters) |
| patch | finding_id, tool, cwe, adjusted_severity, start_line, end_line | pipeline / triage result | trusted after validation |
| patch | rule_id, file, line, description, triage_reasoning, code_snippet | scanner / repository / model | untrusted (inside delimiters) |
| summary | count_total, count_true_positive, count_false_positive, count_needs_review | computed by the pipeline | trusted |
| summary | repo, branch, triage_results_json | repository / model | untrusted (inside delimiters) |
| all | delim_open, delim_close | runner, random per request | generated |

## Constrained decoding vs validation
Structured output enforces the shape of the JSON. It does not guarantee correct content and may not honor every keyword (ranges, patterns). The runner and the backend always validate the schema and the semantics afterwards.

## Building the base model
```
ollama create devsecops-base -f ollama/Modelfile
```
The systemd override is `ollama/override.conf` (installed by the user under `/etc/systemd/system/ollama.service.d/`).

## Status
See `TODO.md` and `CHECKPOINTS.md`.
