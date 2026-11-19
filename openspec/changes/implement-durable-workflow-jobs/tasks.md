# Tasks

## 1. Workflow storage and recovery

- [x] 1.1 Add wf_0002 with attempt-cap/output invariants, bounded attempt metadata and worker heartbeat storage; verify fresh install, baseline upgrade, incompatible-row preflight and disposable rollback/catalog parity while wf_0001 remains unchanged.
- [x] 1.2 Add controlled fenced retry/finalization and bounded SKIP LOCKED expired recovery; verify delayed 5/15-second scheduling, permanent failure, final-attempt crash and rejection of a fourth execution against disposable PostgreSQL.
- [x] 1.3 Harden claim/renew/progress/completion guards and role grants; verify concurrent claims, locked-row skipping, expiration before replacement, stale token/generation rejection, immutable inputs and denial of direct runtime writes; document the new database head and transitions.

## 2. Durable HTTP boundary

- [x] 2.1 Add closed versioned request/status models around 044 contracts, pre-parse 1 MiB bounds and canonical fingerprinting; verify unsupported shapes/versions/labels, equivalent JSON replay, array/string differences and result/state invariants.
- [x] 2.2 Add opt-in private runtime configuration and service bearer authentication; verify disabled diagnostics, invalid-secret redaction, authenticated-only submission/polling, outage 503 and no job creation on rejected requests; document service trust and private settings.
- [x] 2.3 Implement committed POST submission and GET status with existing correlation conventions; verify concurrent equal replay, changed-payload 409, unknown 404, terminal replay, restart durability and sanitized attempt/result responses against PostgreSQL.
- [x] 2.4 Publish additive workflow HTTP contracts with existing release tooling and update affected consumer pins/provenance; verify workflow contract checks and `backend/.venv/bin/python scripts/contracts.py check`, preserving historical releases and diagnostic schemas.

## 3. Worker execution and supervision

- [x] 3.1 Add a bounded credential-free child protocol around BusinessRunner without changing standalone CLI behavior; verify output schema/correlation/lineage, bounded stdout/stderr, sanitized failure events and demonstration eligibility flags.
- [x] 3.2 Add a separate long-lived supervisor with committed claims, 20-second independent renewal of 60-second leases, idle heartbeat and 180-second execution containment; verify blocked-stage renewal, no open execution transaction, timeout/lease-loss termination and child reaping.
- [x] 3.3 Persist fenced execution/provider observations and classify retry versus terminal outcomes; verify three execution budgets, incomplete crash metadata, permanent/deadline failure, successful review/fallback and no duplicate wrapper retries.
- [x] 3.4 Add worker shutdown and readiness capability checks with bounded DB operations; verify no claims after shutdown, stale heartbeat/database/schema readiness failures and unchanged liveness; document worker commands, budgets and recovery limitations.

## 4. Configured environment

- [x] 4.1 Add private workflow runtime exports and preserved service secret plus one real Compose workflow-worker service; verify effective runtime-only mounts, no worker ports/evidence/admin credentials, explicit migration behavior and repeat preparation without rotation; update setup documentation.
- [x] 4.2 Extend local/demo readiness, lifecycle and reset quiescence for the worker/API; verify restart persistence, worker outage, reset during execution, retained ordinary volumes and neighboring-resource safety; document polling walkthrough and deferred 038/039 integration.

## 5. Integration acceptance and delivery evidence

- [x] 5.1 Run an isolated PostgreSQL/Compose acceptance scenario submitting the synthetic 044 snapshot through HTTP, polling completion, restarting API/worker and exercising controlled transient/crash/lease-exhaustion paths; verify retained results, bounded attempts, terminal visibility and scoped cleanup with no live provider calls.
- [x] 5.2 Run workflow `make check POETRY=.venv/bin/poetry`, aggregate HTTP contract checks, relevant database/localdev checks and diagnostic connectivity regression; record results and material limitations in the story task, update owning architecture/runtime docs and synchronize only 045 delivery status.

## Workflow follow-up

- User reviews acceptance evidence before finalization; sync/archive only when requested. Application integration and 046–049 orchestration remain separate stories.
