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
