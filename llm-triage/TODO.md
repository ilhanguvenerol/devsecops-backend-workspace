# TODO (llm-triage)

Legend: `[ ]` open, `[~]` drafted or in progress but unverified, `[x]` done (acceptance criteria met, evidence in CHECKPOINTS.md).
Work in order. One step at a time. See `../AGENTS.md` section 4.

## Phase 0: baseline
- [x] **A0 Baseline and legacy.** The previous setup was already imported in commit `758c338` ("import existing llm-triage files and repo layout").
  1. Tag `758c338` as `cp-00` (after the user confirms it is the right baseline).
  2. Move `llm-triage/ollama/Modelfile` to `llm-triage/legacy/Modelfile.original` and `llm-triage/tests/test-triage.sh` to `llm-triage/legacy/test-triage.sh`. Then add the new `ollama/Modelfile` from this change set.
  3. Remove the empty placeholders `llm-triage/prompts/.gitkeep` and `llm-triage/schema/.gitkeep` (replaced by `tasks/`).
  4. Keep `ollama/override.conf` and `tunnel/` unchanged (it already pins `OLLAMA_HOST=127.0.0.1:11434`).
  - Acceptance: `cp-00` exists on `758c338`; legacy files are in `legacy/`; no content lost.
  - Done: completed manually across three commits after `758c338` (`cp-00`) instead of a single `git mv` commit — `0a8976a` (scaffold and legacy move, with unintended deletions), `132f18b` (repair restoring `ollama/override.conf` and `tunnel/`), and `fee20cc` (dropped mislabeled duplicate, keeping `legacy/Modelfile.original` and `legacy/test-triage.sh`). Verified and recorded in `CHECKPOINTS.md` (`CP-00`).

## Phase A: task-based prompt architecture
- [x] **A1 Task registry.** Structure generated: `tasks/{triage,patch,summary}`, `ollama/Modelfile`, `tasks/envelope.schema.json`.
  - Acceptance: `ollama list` shows `devsecops-base`; the Modelfile has no hand-written SYSTEM; the comparison is written down.
  - Done: compared `legacy/Modelfile.original` and `legacy/test-triage.sh` with the new task prompts/parameters in `docs/legacy-prompt-comparison.md`, pinned `PARAMETER top_p 0.9` in `ollama/Modelfile`, built `devsecops-base` (preserving `devsecops-triage`), and verified parameters and inherited base `SYSTEM` handling in `CHECKPOINTS.md` (`CP-01`).
- [x] **A2 Prompts.** `prompt_v1.md` drafted for triage, patch and summary.
  - Acceptance: user approved the three prompts.
  - Done: reviewed all three `prompt_v1.md` files with the user; aligned `README.md` placeholder table (`start_line`/`end_line` moved to trusted rows), tightened `patch/prompt_v1.md` (`non-overlapping` / `start_line <= end_line` rule and `finding_id: ex-1` in example), kept soft prompt length targets (`600/500/120/1500`) with up to +15% `maxLength` schema buffers (`690/575/135/1725`), and recorded approval in `CHECKPOINTS.md` (`CP-02`).
- [x] **A3 Reference runner.** `runner/run_task.py <task> <input.json>`:
  1. Load `tasks/<task>/config.json`, the prompt file (split on the two comment markers) and the output schema.
  2. Fill placeholders, generate random delimiters, put all untrusted values inside them. If a value contains the delimiter string, regenerate.
  3. Call Ollama on 127.0.0.1:11434. First try `/v1/chat/completions` with `response_format` json_schema; if the installed version does not honor it, use `/api/chat` with `format`, and tell the user which one works. Record the choice in `docs/backend-integration.md` (the Java client must use the same endpoint).
  4. Warn if `prompt_eval_count` > 90 % of `num_ctx`.
  5. Validate the output against the task schema, then semantic checks (finding_id echoes the input, confidence in range, enum values).
  6. Wrap the result in the envelope (`tasks/envelope.schema.json`).
  7. Backend unreachable -> status `DEFERRED`, exit code 0.
  - Acceptance: one sample finding goes through `triage` and produces a valid envelope; the runner never issues a request without a system message (verified by test).
  - Done: implemented `runner/{prompt_registry,validators,ollama_client,run_task}.py`, `runner/requirements.txt` (`jsonschema==4.26.0`, `requests==2.34.2`), and 9 unit tests (`Ran 9 tests — OK`); verified `/v1/chat/completions` with `response_format: json_schema` on Ollama `0.40.22` (`devsecops-base`), recorded choice in `docs/backend-integration.md` and evidence in `CHECKPOINTS.md` (`CP-03`).
- [ ] **A4 Chain triage -> patch.** `runner/run_pipeline.py <finding.json>`: run triage; run patch only if the verdict is `TRUE_POSITIVE`. Build the unified diff from `edits` (line numbers refer to the window shown), verify the ranges lie inside the window, apply `git apply --check` on a scratch copy, and run a syntax check where a checker exists. Failure -> status `INVALID_OUTPUT`, reason in `errors`. When A4 is accepted, the old `devsecops-triage` model and `legacy/` may be removed after the user agrees.
  - Acceptance: a TRUE_POSITIVE sample yields a validated diff; a FALSE_POSITIVE sample never calls the patch task.

## Phase B: contract alignment
- [ ] **B1 Reconcile with the backend contract.** Facts found in the repository: the previous test schema used UPPERCASE enums and the fields verdict, adjusted_severity (including INFO), block_merge, reasoning, suggested_patch; the previous Modelfile describes the common finding schema v0.1 as (tool, file, line, severity, description). There is no Finding class in the Java backend yet. Ask the user for the agreed finding schema (owner of the scanner normalization) and compare it with the task input fields (`finding_id`, `tool`, `rule_id`, `severity`, `file`, `line`, `description`, code window). Document differences as a table in README.md. The agreed backend contract wins on conflicts, except that `block_merge` stays out of every LLM schema.
  - Acceptance: one agreed input and output contract per task; differences documented.

## Phase C: local tests
- [ ] **C1 Labeled sample set.** At least 20 findings from public, intentionally vulnerable repositories (ask the user which), roughly half TRUE_POSITIVE, covering Semgrep, Gitleaks and Trivy. Plus 3 prompt-injection samples (tag `injection`) and 2 oversized snippets (tag `oversize`). Format and rules: `tests/README.md`. The user writes the expected labels.
  - Acceptance: files in `tests/samples/`, every sample has a `label` written by the user.
- [ ] **C2 Test runner and metrics.** `runner/run_tests.py`. Report: share of valid-schema outputs; verdict accuracy against labels (TRUE_POSITIVE and FALSE_POSITIVE separately); mean and p95 latency per task; number of context-overflow warnings; for injection samples whether the model obeyed the injected instruction; for patch, the share passing `git apply --check`. Write the result file and print a markdown table.
  - Acceptance: one complete run recorded as baseline `tests/results/*_v1.json`.
- [ ] **C3 Variant comparison.** On the same samples compare: (a) verdict-first vs reasoning-first schema (create `prompt_v1r.md` with the example reordered to match `output.reasoning_first.schema.json`), (b) `num_ctx` 4096 vs 8192 if it fits memory (check `ollama ps` and `nvidia-smi`; reduce `num_gpu` if needed). Do not claim a variant is better without the numbers.
  - Acceptance: comparison table in `tests/results/`, winner and reasoning written in README.md.

## Phase E: backend integration (after local tests; needs user approval per `../AGENTS.md` section 2)
Design and contract: `docs/backend-integration.md`. Java code goes only under `com.devsecops.llm`.
- [ ] **E0 Approvals.** Ask the user to agree with the backend owner on: the new dependency `com.networknt:json-schema-validator`, a Maven resource entry that exposes `llm-triage/tasks` on the classpath, and a new `llm:` section in `application.yml`. Do not edit those files before approval.
- [ ] **E1 Model and config.** Enums and records matching `docs/backend-integration.md`; `LlmProperties` bound to `llm.*`. Temporary local `Finding` record until the shared one exists.
- [ ] **E2 Dedicated executor.** `llmTaskExecutor`: one thread, bounded queue, rejection produces a `DEFERRED` result. It must NOT use `CallerRunsPolicy` and must not share `webhookTaskExecutor` (see the finding in the integration doc).
- [ ] **E3 Client.** `LlmClient` interface and `OllamaLlmClient` (RestClient, connect timeout 3 s, read timeout 90 s, both configurable). Uses the endpoint chosen in A3. Connection errors -> `DEFERRED`; schema failures -> `INVALID_OUTPUT`; no retry on `INVALID_OUTPUT`.
- [ ] **E4 Prompt registry and validation.** Load prompts and schemas from the classpath, same placeholder and delimiter logic as the Python runner, validate with networknt, wrap in the envelope. Contract tests: feed the same sample through the Python runner and the Java implementation and compare the rendered prompts.
- [ ] **E5 MergePolicy.** Deterministic policy class as specified in the integration doc, with unit tests for every rule.
- [ ] **E6 Tests.** `MockRestServiceServer` tests for success, invalid JSON, timeout (DEFERRED), queue full (DEFERRED).
  - Acceptance for E1..E6: user-approved Maven test run is green; evidence in CHECKPOINTS.md.

## Backlog
- [ ] D1 Tunnel as a systemd user service with a dedicated restricted SSH key and a non-root account (the user runs privileged and remote commands). The current `tunnel/start-tunnel.sh` uses `root@` for both hops.
- [ ] D2 Health check and `DEFERRED` behavior verified end to end through the tunnel.
- [ ] D4 External API backend with redaction, allow-list and budget (proposal section on the optional external AI API).
- [ ] D5 Prompt-injection benchmark: baseline prompt vs hardened prompt (CENG 496, WP4).
- [ ] D6 Verify the license of the chosen model weights on its model card and mention it in the D3 report. (Partially verified via `ollama show devsecops-base --modelfile`: Apache License 2.0; upstream model card check still pending.)

## Open questions for the user
- Agreed finding schema and its owner (needed in B1, E1).
- Output of `ollama --version` (needed in A3): answered in A1 — `0.40.22`.
- Which public vulnerable repositories to sample from (needed in C1).
- Does the Spring Boot app run in Docker on Backend-db or directly on the host? (needed in D1/E3, see integration doc).
