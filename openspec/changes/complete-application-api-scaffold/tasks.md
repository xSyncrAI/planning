# Tasks

## 1. Reproducible local setup

- [x] 1.1 Start implementation tracking by setting xSyncrAI-001 to In Progress in the task file, task index, and backlog Markdown/JSON; verify all four records agree and retain the existing ID, scope, and owner.
- [x] 1.2 Verify Python 3.13 / Poetry 2.x installation from `backend/poetry.lock` in a fresh disposable environment using the documented project-local Poetry approach; preserve the developer's environment and record the successful install or specific blocker in `tasks/xSyncrAI-001.md`.
- [x] 1.3 Correct any demonstrated setup or lockfile inconsistencies and document supported settings, environment activation, Make commands, and process-only health semantics in the backend README; verify the documented install and `make help` commands work as written without introducing external services.

## 2. Configuration and application identity

- [x] 2.1 Align the default API title, environment example, and backend documentation/metadata wording with xSyncrAI while preserving `SYNCRAI_` keys and existing entry-point/factory/router layout; verify default and overridden titles through the created application's OpenAPI schema and regenerate the lockfile only if required by metadata changes.
- [x] 2.2 Add focused behavior coverage for defaults without `.env`, valid file settings, environment-over-file precedence, and rejection of invalid environment/name/debug settings; isolate tests from developer settings and verify the configuration tests pass using `make test`.

## 3. Health and API discovery

- [x] 3.1 Retain or minimally correct GET `/health` and `/health/live` and their existing response contract; verify both route tests return HTTP 200 with `{"status":"ok"}` without external services, and that the README describes liveness rather than readiness.
- [x] 3.2 Verify `/docs` availability and the OpenAPI title/health-path contract with focused tests, correcting only demonstrated gaps; verify tests pass for the default title and a configured title.

## 4. Runtime acceptance and evidence

- [x] 4.1 Run `make check` on the resulting scaffold and record the formatting, lint, and test results in the task file; resolve failures within this change's scope before checking this item complete.
- [x] 4.2 Start the API through `make start` without an optional `.env` or external services; verify actual HTTP responses for both health routes, `/docs`, and `/openapi.json`, and the documented alternate-port startup; record commands/results/any occupied-port limitation and stop only processes created for this check.
- [x] 4.3 Reconcile results against every acceptance criterion in `tasks/xSyncrAI-001.md`, record changed files and remaining limitations, and set the task, index, and backlog Markdown/JSON to Done only if all criteria have evidence; verify tracking consistency and `git diff --check`, keeping secrets and virtual environments out of deliverables.

## Workflow follow-up

- Review implementation evidence before separately requesting OpenSpec archival.
- Commit or push only when requested; neither is an implementation acceptance prerequisite.
