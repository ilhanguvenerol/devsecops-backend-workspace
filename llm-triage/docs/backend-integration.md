# Backend integration contract

Status: design for phase E in `TODO.md`. The Java code is not written yet. Everything here is a proposal to be agreed with the backend owner before `pom.xml`, `application.yml` or `AsyncConfig` are touched.

## 1. What was found in the backend (branch `llm`, commit 758c338)

- Spring Boot 3.3.4, Java 21, Maven, Lombok. Dependencies: `spring-boot-starter-web`, configuration processor, test starter. There is no JSON-Schema validator and no Spring AI. `RestClient` (Spring 6.1) is available through the web starter.
- Only the webhook exists: `GiteaWebhookController` (HMAC check, IP allow-list, publishes `PipelineTriggerEvent`), `PipelineTriggerListener` (`@Async("webhookTaskExecutor")`, currently only logs).
- `AsyncConfig`: `webhookTaskExecutor` with core 2, max 4, queue 100 and **`CallerRunsPolicy`**. When the queue is full the task runs on the HTTP request thread. A 30 to 80 second LLM call there would hold the webhook response past `webhook.gitea.timeout-seconds: 5`. LLM work therefore needs its own executor (see 3.2) and must never run on `webhookTaskExecutor`.
- There is no `Finding` class yet. The earlier LLM Modelfile names the common finding schema v0.1 as (tool, file, line, severity, description).
- `application.yml` has `webhook.gitea.secret: ${GITEA_WEBHOOK_SECRET:change-me-in-production}`. If the variable is missing the app starts with a publicly known secret. Worth a startup check outside the test profile (not part of this work; tell the backend owner).
- `target/` is tracked in git and there is no `.gitignore` (30 build files). Tell the backend owner; do not fix it on this branch without approval.

## 2. Contract

JSON enum values are UPPER_SNAKE_CASE.

| Java enum | Values |
|---|---|
| `Verdict` | `TRUE_POSITIVE`, `FALSE_POSITIVE`, `NEEDS_REVIEW` |
| `Severity` | `INFO`, `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |
| `TaskType` | `TRIAGE`, `PATCH`, `SUMMARY` |
| `BackendType` | `LOCAL`, `EXTERNAL` |
| `ResultStatus` | `OK`, `INVALID_OUTPUT`, `DEFERRED`, `ERROR` |

Task input (triage): `finding_id`, `tool`, `rule_id`, `severity`, `file`, `line`, `description`, plus a code window (`start_line`, `end_line`, `code_snippet` with `NN| ` line prefixes). `tool`, `file`, `line`, `severity`, `description` come from the common finding schema v0.1; `finding_id`, `rule_id` and the code window are additions to be agreed (TODO B1).

Task output: the schemas in `tasks/<task>/output.schema.json`. Envelope: `tasks/envelope.schema.json`.

Illustrative Java shapes (not compiled):

```java
public record TriageOutput(String findingId, Verdict verdict, Severity adjustedSeverity,
                           String cwe, double confidence, String reasoning) {}
public record TaskResult<T>(String schemaVersion, TaskType task, String promptVersion, String model,
                            BackendType backend, ResultStatus status, long latencyMs,
                            Integer promptEvalCount, Integer evalCount, T output, List<String> errors) {}
```
Jackson maps snake_case JSON with `PropertyNamingStrategies.SNAKE_CASE`; configure it on a dedicated mapper for this package rather than changing the shared one.

## 3. Design requirements

### 3.1 Prompts and schemas have one source of truth
`llm-triage/tasks/**` is exposed to the classpath by a Maven resource entry (target path `llm/tasks`), so the backend reads the same files as the Python runner. No copies.

### 3.2 Dedicated executor
- Bean `llmTaskExecutor`: core 1, max 1, bounded queue (default 20).
- Rejection handler: produce a `DEFERRED` result. Never `CallerRunsPolicy`.
- One thread because a single 4 GB GPU serves one request at a time; more threads only queue inside Ollama and trigger read timeouts.
- Per scan, triage findings in descending severity order and stop at `llm.max-findings-per-scan` (default 30). Remaining findings are `DEFERRED`. At 30 to 80 seconds per finding, a full queue takes tens of minutes; the pipeline must not wait for it.

### 3.3 Client
- `LlmClient` interface with a local Ollama implementation; the external OpenAI-compatible backend (proposal, optional) is a second implementation behind the same interface later.
- `RestClient`, connect timeout 3 s, read timeout 90 s, both configurable (measured in A3 on RTX 3050 4 GB at `5%/95% CPU/GPU`: ~79 s cold model load, ~10.6 s warm request within `OLLAMA_KEEP_ALIVE=15m`; if GPU discovery fails and Ollama falls back to `100% CPU`, warm latency rises to ~36 s and cold load to ~85 s — keep read timeout configurable and consider 120 s if cold starts are common).
- **Chosen endpoint (verified in TODO A3 on Ollama `0.40.22` with `devsecops-base`):** `POST /v1/chat/completions` with `response_format: { "type": "json_schema", "json_schema": { "name": "<task>_output", "strict": true, "schema": <output.schema.json> } }`, `stream: false`, `temperature`, `max_tokens` (= `num_predict`), and `seed`. Verified to honor JSON schema constrained decoding and return `usage.prompt_tokens` / `usage.completion_tokens` (mapped to `prompt_eval_count` / `eval_count`). Both `LOCAL` (Ollama) and the future `EXTERNAL` OpenAI-compatible backend therefore share the same wire format. The client must always send an explicit non-empty `system` message first (`AGENTS.md` rule 5).
- Connection refused, timeout or tunnel down -> `DEFERRED`. Schema or semantic validation failure -> `INVALID_OUTPUT`. No retry on `INVALID_OUTPUT` (temperature is low and the seed fixed, so a retry repeats the result). Connection errors may be retried with backoff, at most twice.
- Validate output with `com.networknt:json-schema-validator`, then check semantics: `finding_id` equals the input id, confidence in 0..1, every enum value known.
- Log task, finding id, status and latency only. Never log snippets, secrets or prompts.

### 3.4 Configuration (proposal)
```yaml
llm:
  enabled: true
  backend: LOCAL
  max-findings-per-scan: 30
  local:
    base-url: http://127.0.0.1:11434
    model: devsecops-base
    connect-timeout: 3s
    read-timeout: 90s
  executor:
    queue-capacity: 20
```
If the backend app runs in Docker on Backend-db, `127.0.0.1` inside the container is not the host. The tunnel binds the host loopback only. Options: run the container with host networking, or bind the tunnel on the Docker bridge address (needs `GatewayPorts clientspecified` on Backend-db's sshd, which widens exposure and needs a decision). Ask the user how the app is deployed before choosing (TODO D1/E3).

### 3.5 MergePolicy (deterministic, unit tested)
Inputs: scanner severity and tool per finding, optional triage result, optional human decision. The LLM result is advisory.
1. Effective severity = max(scanner severity, `adjusted_severity` if triage status is `OK`). The LLM can raise, never lower.
2. `FALSE_POSITIVE` creates a dismissal suggestion that waits for human approval. It never resolves a finding by itself.
3. Gitleaks (secret) findings never produce a dismissal suggestion.
4. A finding with effective severity at or above the configured blocking threshold (default `CRITICAL`, to be aligned with the team's gate definition) blocks the merge until a human resolves it.
5. Triage status `DEFERRED`, `INVALID_OUTPUT` or `ERROR` has no effect on the policy: the scanner severity alone decides, and the pipeline continues.
6. Patches are proposals. A patch is attached to a merge request only after validation and is never applied or merged automatically.

### 3.6 Tests
`MockRestServiceServer` for: valid response, invalid JSON, schema violation, timeout (`DEFERRED`), queue full (`DEFERRED`). Unit tests for every MergePolicy rule. Contract test: the Java prompt rendering equals the Python runner's rendering for the same sample (same delimiter injected).
