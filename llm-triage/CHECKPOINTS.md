# CHECKPOINTS

A checkpoint is a verified, committed state we can return to. Every completed TODO step creates one.

## Rules
1. After a step meets its acceptance criteria, add an entry below, commit, and create the tag `cp-NN`.
2. Evidence must be real: the command and a short output excerpt, or the path of the result file. No evidence, no checkpoint.
3. The agent fills in the entry. The user sets "Confirmed by user".
4. Rolling back is done by the user, non-destructively:
   - inspect: `git diff cp-NN`
   - restore a path: `git restore --source=cp-NN -- <path>`
   - branch from it: `git switch -c recover-from-cpNN cp-NN`
   Hard resets are not part of the routine.
5. Changes outside the repository (for example under `/etc`) are not covered by git. Back them up first and note the backup path in the entry.

## Entry template
```
### CP-NN: <title>
- Date:
- Steps: <TODO ids>
- Commit / tag: <hash> / cp-NN
- What changed:
- Evidence:
- Out-of-repo changes and backups:
- Rollback notes:
- Confirmed by user: yes / no
```

## Log

### CP-00: Baseline before refactor
- Date: 2026-12-17
- Steps: A0
- Commit / tag: `758c338` / `cp-00` (A0 completion commits on `llm`: `0a8976a`, `132f18b`, `fee20cc`)
- What changed: Imported the original single-prompt setup into `llm-triage/` at `758c338` (`cp-00`), then reorganized under A0: preserved original `Modelfile` (`llm-triage/legacy/Modelfile.original`) and `test-triage.sh` (`llm-triage/legacy/test-triage.sh`), kept `ollama/override.conf` and `tunnel/` intact (repaired in `132f18b` after unintended deletions in `0a8976a`, cleaned up duplicate legacy Modelfile in `fee20cc`), removed empty `prompts/.gitkeep` and `schema/.gitkeep`, and added the parameter-only `ollama/Modelfile` and `tasks/` scaffold.
- Evidence:
  - `git log --oneline --decorate -n 10`:
    - `758c338 (tag: cp-00) chore(llm): import existing llm-triage files and repo layout`
    - `0a8976a A0: task-based prompt scaffold, AGENTS.md, legacy move`
    - `132f18b A0: restore override.conf and tunnel files, keep legacy under llm-triage/legacy`
    - `fee20cc (HEAD -> llm, origin/llm) A0: drop mislabeled legacy Modelfile (real original is Modelfile.original)`
  - `git ls-tree -r HEAD llm-triage` confirms `llm-triage/legacy/Modelfile.original`, `llm-triage/legacy/test-triage.sh`, `llm-triage/ollama/override.conf`, `llm-triage/ollama/Modelfile`, `llm-triage/tunnel/README.md`, and `llm-triage/tunnel/start-tunnel.sh` are present, and `prompts/.gitkeep` / `schema/.gitkeep` are removed.
- Out-of-repo changes and backups: None (system Ollama override under `/etc/systemd/system/ollama.service.d/` and existing `devsecops-triage` Ollama model untouched).
- Rollback notes: Inspect with `git diff cp-00`, restore a file with `git restore --source=cp-00 -- <path>`, or branch with `git switch -c recover-from-cp00 cp-00`.
- Confirmed by user: yes

### CP-01: Task registry and devsecops-base model
- Date: 2026-12-17
- Steps: A1
- Commit / tag: HEAD at `cp-01` / `cp-01`
- What changed:
  - Added `PARAMETER top_p 0.9` to `llm-triage/ollama/Modelfile` for explicit parity with `devsecops-triage` and reproducible comparisons; kept the file free of any hand-written `SYSTEM` directive.
  - Built Ollama model `devsecops-base` from `llm-triage/ollama/Modelfile` while preserving `devsecops-triage` until step A4.
  - Documented the legacy vs. task-based prompt and parameter comparison in `llm-triage/docs/legacy-prompt-comparison.md`.
  - Updated `AGENTS.md` rule 5 (clarifying inherited base `SYSTEM` handling and runner system-message requirement) and `llm-triage/TODO.md` (added system-message test criterion to A3, noted partial Apache 2.0 license verification in D6, recorded Ollama version in open questions).
- Evidence:
  - `ollama --version`: `ollama version is 0.40.22`
  - `ollama create devsecops-base -f llm-triage/ollama/Modelfile`: `writing manifest` / `success` (created layer `sha256:c7d337e3d923811bfdbcf16059584eea96a0ac8b20142560dc53ba7d40f1444f`)
  - `ollama list`: shows `devsecops-base:latest` (4.7 GB), `devsecops-triage:latest` (4.7 GB), and `qwen2.5-coder:7b` (4.7 GB)
  - `ollama show qwen2.5-coder:7b --parameters`: empty output (no base-model overrides)
  - `ollama show devsecops-triage --parameters`: `num_ctx 4096`, `num_gpu 20`, `temperature 0.1`, `top_p 0.9`
  - `ollama show devsecops-base --parameters`: `seed 42`, `temperature 0.1`, `top_p 0.9`, `num_ctx 4096`, `num_gpu 20`
  - `ollama show devsecops-base --modelfile`: contains inherited base-model line `SYSTEM You are Qwen, created by Alibaba Cloud. You are a helpful assistant.` (no hand-written `SYSTEM` in `llm-triage/ollama/Modelfile`; overridden per request by explicit system messages per `AGENTS.md` rule 5) and `Apache License Version 2.0` license block
  - Comparison document: `llm-triage/docs/legacy-prompt-comparison.md`
- Out-of-repo changes and backups: Created local Ollama model `devsecops-base:latest` inside Ollama's model store; existing `devsecops-triage:latest` and `/etc/systemd/system/ollama.service.d/override.conf` were not modified.
- Rollback notes: Remove the model with `ollama rm devsecops-base` if needed; inspect or restore repo files against `cp-00` or `27b2873` (`git diff 27b2873`).
- Confirmed by user: yes

### CP-02: Prompts v1 reviewed and aligned with README and schemas
- Date: 2026-12-17
- Steps: A2
- Commit / tag: HEAD at `cp-02` / `cp-02`
- What changed:
  - Aligned `llm-triage/README.md` placeholder table with `triage/prompt_v1.md` and `patch/prompt_v1.md` by moving runner-computed `start_line` and `end_line` to the trusted rows (matching their placement outside untrusted delimiters).
  - Updated `llm-triage/tasks/patch/prompt_v1.md` to require non-overlapping edits with `start_line <= end_line` and included `finding_id: ex-1` in the example input block.
  - Applied a soft-target / buffered-schema design: kept prompt length targets tight (`triage.reasoning` 600, `patch.explanation` 500, `summary.headline` 120, `summary.body_markdown` 1500) while raising JSON schema `maxLength` caps by up to +15% (`690` including `output.reasoning_first.schema.json`, `575`, `135`, `1725`) to prevent false `INVALID_OUTPUT` rejections from slight overshoots without risking `num_predict` truncation.
  - Kept `llm-triage/tasks/summary/prompt_v1.md` zero-shot to preserve context budget for multi-finding scans.
- Evidence:
  - Placeholder parity check across `llm-triage/README.md` and all three `tasks/*/prompt_v1.md` files: all 22 unique placeholders (20 task placeholders plus `delim_open` and `delim_close`) match in name, trust classification, and delimiter placement.
  - Prompt and schema consistency verified across `tasks/triage/{prompt_v1.md,output.schema.json,output.reasoning_first.schema.json}`, `tasks/patch/{prompt_v1.md,output.schema.json}`, and `tasks/summary/{prompt_v1.md,output.schema.json}`.
  - User reviewed and approved all three prompts and Option A length-buffer design in step A2.
- Out-of-repo changes and backups: None.
- Rollback notes: Inspect with `git diff cp-01` or restore files from `cp-01` via `git restore --source=cp-01 -- <path>`.
- Confirmed by user: yes
