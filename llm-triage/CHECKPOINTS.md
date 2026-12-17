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
- Steps: A0
- Commit / tag: 758c338 / cp-00 (tag to be created)
- What changed: previous single-prompt setup imported into `llm-triage/` (Modelfile with embedded SYSTEM prompt, override.conf, test-triage.sh, tunnel scripts).
- Evidence: `git log --oneline` shows `758c338 chore(llm): import existing llm-triage files and repo layout`.
- Confirmed by user: no
