# Tasks

## 1. Service foundation

- [x] 1.1 Set xSyncrAI-003 to In Progress in its task record, task index, and exact backlog Markdown/JSON entries; verify all statuses agree and no other story's status changes.
- [x] 1.2 Create `agentic-workflow/` using backend source/tooling conventions without copying its environment, credentials, caches, or runtime imports; declare Python 3.13, Poetry 2.x, `langgraph` as a runtime dependency, and service-local metadata/lockfile, then verify a clean disposable-environment install using the new lockfile.
- [x] 1.3 Implement isolated workflow settings, default loopback port 8001 with override, health routes, and API discovery; add focused configuration/health/docs tests and service README setup/settings examples, verifying defaults, file/process precedence, invalid settings, and isolation from backend settings with `make test`.

## 2. Versioned contracts and real demo graph

- [x] 2.1 Define the v1 request/result models from the demo specification, including required version, UUID correlation, strict bounded nonblank input, extra-field rejection, and typed completed output; verify valid/boundary/invalid-model tests and document the JSON contract with a credential-free sample.
- [x] 2.2 Implement a compiled LangGraph with normalize_message and build_result nodes and a shared validated runner; verify actual graph execution, whitespace normalization, node order, repeated execution, and separate state for different request IDs/messages in graph tests.
- [x] 2.3 Add POST /internal/v1/demo-runs with HTTP 200 completed results, 422 input validation before graph invocation, and generic correlated 500 failures for graph/invalid-output errors; verify API success and test-injected failure cases, ensure future /internal/v1/runs is not aliased, and document this endpoint as a synchronous demo only.

## 3. Worker entry point and architecture alignment

- [x] 3.1 Add `python -m src.worker` and a quiet `make worker` target using the same contracts/runner with one JSON request on stdin and one JSON result on stdout; verify HTTP/CLI result parity and successful subprocess exit without an API server, and document both worker commands and the sample stdin format.
- [x] 3.2 Handle malformed JSON, invalid requests, and execution/invalid-result failures in the worker with nonzero exit, generic stderr codes, and no successful stdout or stack/input disclosure; verify subprocess input-error cases and test-injected runner failures.
- [x] 3.3 Add a narrowly scoped architecture note for the approved diagnostic endpoint and one-shot worker while preserving future durable-job requirements; verify documentation links and review that xSyncrAI-004/043/044/045, existing backend/frontend behavior, and maintained specifications were not broadened or marked complete.

## 4. Integrated acceptance and evidence

- [x] 4.1 Run fresh locked installation and `make check` for the completed service, then record Python/Poetry/LangGraph versions, formatting/lint/test outcomes, and changed files in `tasks/xSyncrAI-003.md`; resolve failures before marking complete.
- [x] 4.2 Start through the documented Make target on 8001 and with override 8002 without an optional environment file or external dependencies; verify real HTTP health/docs/OpenAPI and demo success/validation errors, compare the documented CLI sample result, record evidence, and stop only verification processes created for the checks.
- [x] 4.3 Reconcile every acceptance criterion with evidence, validate OpenSpec strictly, check local links and `git diff --check`, and synchronize task/index/backlog Markdown/JSON to Done only when verified; ensure no other task status, credentials, local environments, or unrelated pending work changed.

## Workflow follow-up

- Review implementation evidence before separately requesting archival.
- Commit and push only when requested. The demo does not establish durable processing, business reconciliation, real model reasoning, or secure hosted access.
