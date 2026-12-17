# AGENTS.md: devsecops-backend-workspace

Instructions for AI coding agents (Antigravity, Gemini, etc.) working in this repository.
Read this file completely at the start of every session. Then read `llm-triage/TODO.md` and `llm-triage/CHECKPOINTS.md`.
Talk to the user in Turkish. Write code, prompts, schemas, comments and documentation in English.

## 1. What this repository is

CENG 495 DevSecOps platform. Platform flow: Gitea webhook -> Semgrep / Gitleaks / Trivy scans -> **LLM triage** -> Spring Boot backend -> Proxmox deployment.

This repository has two parts:

1. **Spring Boot backend** (Java 21, Spring Boot 3.3.4, Maven, Lombok). Package root `com.devsecops`. Today it contains only the Gitea webhook (`com.devsecops.webhook`): HMAC validation, event publishing, an async listener. It belongs to another team member.
2. **`llm-triage/`**: the local LLM triage component (work package WP6): task prompts, output schemas, Ollama model parameters, a reference runner, tests, tunnel and systemd files. This is where we work.

Branch `llm` is the working branch for the LLM part.

LLM environment: Fedora laptop (RTX 3050 4 GB VRAM, 16 GB RAM) running Ollama on 127.0.0.1:11434, base model `qwen2.5-coder:7b` (Q4_K_M). A reverse SSH tunnel makes it reachable from the backend host. The backend must keep working when the laptop is off.

Three LLM tasks, each with its own prompt, schema and config under `llm-triage/tasks/<task>/`:
- `triage`: assess one finding (verdict, severity, CWE, confidence, reasoning).
- `patch`: for a confirmed finding only, propose line edits. The runner builds the unified diff and checks it with `git apply --check`.
- `summary`: short neutral summary for a merge request or dashboard.

## 2. Scope: what you may change

- Free to create and edit: everything under `llm-triage/`, new Java code under `src/main/java/com/devsecops/llm/` and `src/test/java/com/devsecops/llm/`.
- Ask the user BEFORE touching: `pom.xml`, `src/main/resources/application.yml`, `AsyncConfig.java`, anything under `com.devsecops.webhook`, any file in the repository root, or `.gitignore`. Keep such changes minimal and explain them. Other people work on these files.
- Never edit or commit anything under `target/` (build output).

## 3. Non-negotiable rules

1. The LLM never decides whether a merge is blocked. No `block_merge` (or equivalent) field may exist in any LLM output schema. Blocking is decided by deterministic backend policy.
2. The LLM may raise severity. Lowering severity or dismissing a finding requires human approval. Secret findings (Gitleaks) and scanner-critical findings are never lowered or dismissed automatically. The runner must not implement automatic lowering.
3. All repository-derived text (file paths, code, comments, scanner messages, branch names) and all earlier model output are untrusted data. They go only inside per-request random delimiters, never into the instruction part of a prompt.
4. Ollama listens on 127.0.0.1 only. `OLLAMA_HOST` stays `127.0.0.1:11434`. Never propose exposing it to a network.
5. The Modelfile contains no hand-written SYSTEM prompt. The default SYSTEM inherited from the base model is overridden by an explicit system message sent with every request; the runner must always send a system message. Prompts are files under `llm-triage/tasks/`.
6. Prompt versions are immutable once any result file refers to them. To change a prompt, copy it to `prompt_v(N+1).md` and update `config.json`.
7. If the LLM backend is unreachable or overloaded, the result status is `DEFERRED`. LLM work never blocks the webhook thread or the pipeline.
8. Model output is untrusted: validate against the JSON schema, then semantic checks, then (for patches) `git apply --check` and a syntax check, before anything is accepted. Patches are never applied automatically.
9. Test data comes only from public, intentionally vulnerable repositories. Never use this team's own code. Expected labels are written by a human, never by a model.
10. Do not change the model or the architecture (no vLLM, no other inference server, no other model) unless the user asks.
11. Never log code snippets, secrets or full prompts. Log ids, task, status and latency only.

## 4. Working protocol

- At session start: read AGENTS.md, `llm-triage/TODO.md`, `llm-triage/CHECKPOINTS.md`. State in one line which step is current.
- Work on one TODO item at a time, in order, unless the user reprioritizes. Do not start the next item before its acceptance criteria are met AND the user confirmed.
- Before starting a step: `git status` must be clean (commit or ask the user).
- After finishing a step: tick the box in `TODO.md` with a short note, add an entry to `CHECKPOINTS.md` with real evidence (command and output excerpt, or the result file path), commit with message `<step-id>: <summary>`, and create the git tag `cp-NN`.
- Never mark an acceptance criterion as met without recorded evidence.
- Do not guess. If information is missing, ask. Currently unknown (ask when the step needs it): the shared Finding model of the backend, the Ollama version, whether the backend runs in Docker on Backend-db, which public vulnerable repositories to use.
- Keep changes small and reviewable. After each change summarize the diff in a few lines.

## 5. Command policy

- Ask the user for approval before running any shell command.
- NEVER run: `sudo`, `ssh`, `scp`, `rsync` to a remote host, `systemctl`, anything that writes under `/etc`, `/usr`, `/var` or `~/.ssh`, `rm -rf`, `git push --force`, `git reset --hard`, `git clean -fd`.
- For those, print the exact commands for the user, explain what they do, and wait for the user to paste the output.
- Never read, print or copy secrets: `~/.ssh/*`, `.env` files, tokens, API keys, `GITEA_WEBHOOK_SECRET`.
- Network during development: only `http://127.0.0.1:11434`. Downloading dependencies (Maven, pip) or public sample repositories requires the user's approval first.

## 6. Repository map

```
AGENTS.md
pom.xml  src/                          Spring Boot backend (see section 2 for scope)
llm-triage/
  TODO.md  CHECKPOINTS.md  README.md
  docs/backend-integration.md          contract between this component and the backend
  ollama/Modelfile                     model parameters only
  ollama/override.conf                 systemd override for Ollama (installed by the user)
  tasks/envelope.schema.json           result envelope added by the runner/backend
  tasks/<task>/prompt_vN.md            <!-- SYSTEM --> and <!-- USER --> sections
  tasks/<task>/output.schema.json      schema of what the LLM generates
  tasks/<task>/config.json             temperature, num_predict, seed, context window, only_if
  runner/                              reference runner (Python), created in step A3
  tests/samples/  tests/results/       labeled findings and result files
  tunnel/                              reverse SSH tunnel files
  legacy/                              previous single-prompt setup, kept until step A4 is done
```

## 7. Conventions

- JSON enum values are UPPER_SNAKE_CASE to map directly onto Java enums: `TRUE_POSITIVE`, `FALSE_POSITIVE`, `NEEDS_REVIEW`; `INFO`, `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`; envelope `status`: `OK`, `INVALID_OUTPUT`, `DEFERRED`, `ERROR`. Directory names and `config.json` keys stay lowercase.
- Prompt file format: two sections introduced by the HTML comments `<!-- SYSTEM -->` and `<!-- USER -->`. Placeholders are `{{name}}`. `{{delim_open}}` and `{{delim_close}}` are generated per request as a random token, for example `<<DATA_a91f3c>>` and `<<END_a91f3c>>`.
- Schemas: JSON Schema Draft 2020-12, `additionalProperties: false`, closed enums, `maxLength` on every string. Constrained decoding enforces structure only; ranges and semantics are also checked by the validator.
- The LLM output schema contains only fields the LLM generates. `schema_version`, `model`, `prompt_version`, `backend`, `latency_ms`, `status` live in the envelope and are added by the runner or backend.
- Runner (Python 3.11+): minimal dependencies (`jsonschema`, `requests`), pinned in `llm-triage/runner/requirements.txt`. Warn when `prompt_eval_count` exceeds 90 % of `num_ctx` (silent truncation).
- Result files: `llm-triage/tests/results/YYYYMMDD-HHMM_<task>_<prompt_version>.json`.
- `num_ctx` is fixed in the Modelfile and identical for all tasks. Per request only `temperature`, `num_predict` and `seed` change. `OLLAMA_MAX_LOADED_MODELS=1` is set, so all tasks use the same base model.
- Java: follow the existing style: package by feature (`com.devsecops.llm.{config,client,model,policy,service}`), constructor injection with Lombok `@RequiredArgsConstructor`, `@ConfigurationProperties` for settings, `@Slf4j` for logging, records for DTOs, JUnit 5 + AssertJ + Mockito. Test HTTP clients with `MockRestServiceServer`, not a live Ollama.
- Compile and test Java only after the user approves the Maven run (it needs network for dependencies). Never claim Java code works without a recorded test run.

## 8. Definition of done for a step

1. The step's acceptance criteria in `llm-triage/TODO.md` are met, with evidence.
2. No rule in section 3 is violated and section 2 scope was respected.
3. `TODO.md` and `CHECKPOINTS.md` are updated; the commit and tag exist.
4. The user has confirmed.
