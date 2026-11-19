# Design

## Context

See [proposal](proposal.md) for motivation and [persistence delta](specs/analysis-persistence/spec.md) for observable behavior. Story 045 depends on delivered 006/044. The user accepted the exploration recommendation on November 18, 2026: execute the existing credential-free 044 graph first, without assembling 046–049.

`agentic-workflow/migrations/versions/wf_0001/upgrade.sql` already defines two workflow tables, immutable-input protection, idempotent enqueue and privileged claim/renew/finish functions. Runtime has SELECT and controlled function execution, not unrestricted table mutation. Claim increments generation/count and handles expired exhaustion; finish only supports terminal success/failure. Recovery has no delayed retry transition, and attempt rows lack provider metadata. Published definitions require a new revision and frozen catalog, not edits to wf_0001 or the independent 005 reference.

`src/apis/__init__.py` only wires diagnostic/health routes. `src/business_worker.py` is bounded stdin execution; `BusinessRunner` and its `ProcessingFailure` classification provide the initial runner boundary. `src/database.py` offers opt-in short synchronous transactions with a one-connection pool. Compose currently gives the workflow no database credentials or evidence mount and runs no queue consumer. The worker must not starve renewal by holding that single connection while executing.

## Goals / Non-Goals

**Goals:** Recoverable immutable jobs, authenticated HTTP acceptance/polling, short transactions, independent renewal, enforceable attempt caps, sanitized diagnostics and isolated PostgreSQL evidence.

**Non-Goals:** Production reconciliation, 046–049 orchestration, application case changes/import, reviewer actions, payment, human graph suspension, node checkpoint recovery, arbitrary graph selection, or a manual-retry endpoint. A future manual retry creates a separately visible new request UUID. Existing 044 unsupported shapes/corrections remain unsupported; this slice must not imply full MVP input support.

## Decisions

### 1. One closed HTTP envelope around the existing runner

Use a durable transport version `durable-skeleton-v1` with a closed `input` containing the existing `BusinessRequest`. Metadata.request_id is the idempotency identity; do not introduce a second independent key. Enforce a 1 MiB raw HTTP body limit before JSON parsing, strict existing field/version limits, and explicit rejection of evaluation labels. Accept only the known skeleton graph/version. Validate the completed `BusinessResult` using existing correlation/lineage checks before persistence; retain demonstration mode, stub observations and false production eligibility.

POST `/internal/v1/runs` returns 202 with request ID, job ID, processing state and status URL after commit, including equal replays. GET `/internal/v1/runs/{request_id}` returns 200 for existing requests, 404 for absent ones, and a closed response with transport version, identities/revisions, state, attempt count/limit, next eligibility, bounded progress, timestamps, sanitized attempt summaries and either result or terminal error. Intermediate retry errors belong in attempt history, not terminal_error. Failed/queued/running responses have no completed result. Do not echo the input snapshot or lease secrets. Expose the latest progress as observational, never authoritative business state.

Return 401 for absent/invalid service credentials, 413 for oversized bodies, 422 for invalid/unsupported envelopes, 409 `idempotency_conflict` for changed payload and 503 for disabled/unavailable durable capability. Reuse existing correlation/error conventions. Export and publish additive workflow schemas through the repository's release tooling and update relevant pinned consumers with provenance; do not mutate historical releases. Alternatives: unvalidated arbitrary JSON jobs defer errors and weaken replay; reusing the diagnostic route would break its synchronous meaning.

### 2. Explicit service trust and opt-in configuration

Enable durable API/worker only with validated private configuration: a workflow runtime database capability, service bearer secret and durable enable flag. Generate a random local service secret during explicit private-profile preparation, preserve it on repeat preparation, mount it read-only, compare credentials safely and never log them. A single local application-service principal may submit/poll across organizations; organization identity is trusted only after service authentication, and payload UUIDs alone never authorize access. This is not an owner-session or browser route. Future multi-principal/production authorization is a separate contract change.

Keep the secret only in operator/internal callers and the configured workflow API; do not add browser configuration or application dispatch. The worker needs runtime DB capability, not the HTTP secret. Disabled mode requires neither DB nor credentials and preserves diagnostics. Enabled missing/invalid private settings fail configuration safely. DB/schema outages produce readiness failure and 503 rather than success. Alternatives: loopback alone does not authenticate callers; owner cookies conflate public and internal authority.

### 3. Canonical replay and short storage operations

Fingerprint canonical validated envelope JSON (sorted object keys, stable UTF-8 encoding, insignificant whitespace removed; array ordering and exact string/decimal text retained). Store the validated snapshot and fingerprint. Equal replays return the prior row; any changed envelope or metadata conflicts even when a caller supplies an equal hash. Compute fingerprints server-side and use existing atomic enqueue semantics. No transaction crosses graph or external work.

Use a new `wf_0002` migration for guarded transitions, output invariants and attempt evidence. Enforce attempt_limit <= 3; old incompatible rows must cause an actionable preflight failure rather than silent truncation. Require consistent result/error/state combinations and protect final-state transitions. Retain current runtime restrictions and search-path-safe SECURITY DEFINER functions with PUBLIC execution revoked. Include expected catalogs and upgrade/rollback verification in existing migration tooling. Add a persisted worker heartbeat record and bounded attempt/progress JSON metadata with server-side shape/size limits. SQL functions validate fixed lease/retry ranges; callers cannot override the execution cap or inject arbitrary scheduling.

### 4. A supervisor owns leases and an isolated child owns execution

Run one separate long-lived consumer process, one execution at a time. The supervisor claims with `FOR UPDATE SKIP LOCKED` and fresh UUID token, commits, then launches an owned child running the existing BusinessRunner through a bounded JSON protocol. The child receives only the frozen snapshot, no database or service credentials. Keep the current standalone CLI unchanged. A dedicated child boundary provides termination/reaping even when synchronous graph work blocks; a graph thread alone cannot guarantee shutdown.

Default lease: 60 seconds; heartbeat every 20 seconds; idle polling every 1 second. Use short DB operations with 5-second statement/lock bounds, no connection held during child work, and database clock for eligibility/expiry. Supervisor independently renews and updates worker heartbeat; progress events are optional bounded stage observations and never gate renewal. Worker heartbeat also runs while idle; readiness considers it stale after 60 seconds. Readiness queries check supported schema/functions/runtime capability separately from liveness.

On any renewal rejection or uncertain renewal caused by DB failure, stop/terminate/reap the child and do not publish or schedule a retry. The lease will expire for database recovery. Every progress, retry and completion call checks state, token, generation and unexpired DB-clock lease. Even a worker returning before replacement cannot revive an expired lease. Token/generation and state guards also fence post-completion writes. Bound child stdout/stderr, sanitize failures, enforce 180 seconds including final validation, and terminate/reap the child on timeout or shutdown. Start no new claim after shutdown begins. No durable node checkpoint is promised.

### 5. Atomic retry and expired-worker recovery

Keep states queued/running/completed/failed. A fenced failure transition closes the current attempt and either queues the immutable job for its next available_at or records terminal failure, atomically. Clear lease/progress appropriately; retain prior attempt evidence. Use 5-second then 15-second backoff, measured from recorded failure. Recognized transient ProcessingFailure values permit retry; permanent schema/reference/authorization failures, malformed child output, unexpected exceptions and deadline exhaustion terminate. Successful blockers and explanation fallback complete.

Replace the baseline broad expired-job updates with bounded locked recovery: select expired rows in short `SKIP LOCKED` batches, mark the abandoned attempt ended, then schedule its next execution with the same 5/15-second policy or finalize exhaustion. Separate recovery from claiming so backoff is persisted and multiple consumers cannot race an unfenced sweep. All claim paths enforce three executions; expired recovery never resets count. A process crash after claim consumes an execution even if provider work cannot be proven to have started. At-least-once execution is expected; exactly-once model calls are not claimed.

### 6. Honest execution and provider evidence

Persist execution number, generation, start/end, sanitized failure classification and observed provider-attempt metadata. The supervisor records bounded child events through fenced calls; success/failure closes the attempt atomically. Six calls per execution and three executions yield at most 18 dispatched calls under the runner contract. A crash may leave provider observations incomplete; mark completeness explicitly instead of claiming zero usage or reconstructing unknown calls. Recorded 044 dispatches remain credential-free adapter dispatches, not live model usage. Provider retry ownership remains in the existing runner, not an additional wrapper retry loop.

### 7. Compose and operational boundaries

Add one workflow-worker service using the workflow image and a separate command, with private runtime DB credentials; wire the workflow API with its own runtime capability and service secret. No ports on the worker, no evidence mounts, no administrative/migration credentials. Extend explicit preparation exports, initialization head checks, readiness, demo start/stop/reset and isolated harness ownership checks. Reset must quiesce the worker/API before replacing its database. Ordinary shutdown retains jobs/results. Schema administration remains an explicit command before readiness succeeds; API/worker startup never migrates.

## Risks / Trade-offs

- Crash or lease loss can repeat computation -> count every claimed execution, fence publication and retain incomplete-attempt evidence; no external business writes.
- A single runtime role can inspect all workflow jobs -> keep credentials private and service-only; browser access remains through future authorized application APIs.
- Worker/database outage can strand in-flight work temporarily -> stop publication, expire leases and recover under bounded scheduling; expose readiness separately.
- Process isolation adds protocol and shutdown complexity -> reuse existing graph validation, cap child output and verify forced termination/reaping in Linux/Compose.
- Skeleton results can look complete -> preserve all demonstration flags and explicitly document separate 046–049 commands and deferred application integration.

## Migration Plan

1. Add wf_0002 assets/catalog and disposable upgrade verification without modifying wf_0001; preflight existing limits/state compatibility.
2. Explicitly stop old consumers, apply the selected-target migration and publish compatible HTTP contracts/configuration documentation.
3. Prepare private runtime/HTTP credentials, enable durable API and one consumer, and verify readiness plus authenticated synthetic submission/recovery.
4. Roll back runtime by disabling durable processing and stopping its consumer while retaining workflow data. Database downgrade is permitted only on verified disposable targets; production-like retained profiles require a reviewed forward repair. Do not erase jobs to roll back.

## Verification

Real disposable PostgreSQL: concurrent equal/changed enqueue, competing claims, locked-row skipping, committed visibility during blocked execution, independent renewal, expiration without replacement, stale generation/token writes, delayed retry, final-attempt crash, three-execution enforcement, role isolation and output/input invariants. Use injectable scheduling for unit coverage and short controlled leases in isolated integration tests without weakening runtime defaults.

HTTP/worker: authentication, body limits, unsupported versions, redaction, restart persistence, closed status, output tampering, permanent/transient classification, fallback success, incomplete crash metadata, deadline/lease-loss termination and no unreaped child. Compose: real worker readiness/outage, restart recovery, retained data, runtime-only mounts, reset quiescence and neighboring-resource preservation. Run workflow make check, aggregate contract checks, relevant database/localdev suites and isolated acceptance; record actual results during apply. Planning itself runs no provider, database or container workloads.

## Open Questions

No blocking product decisions remain for this scope. Module names and the additive release number can follow repository conventions during implementation; changes to runner scope, retry caps or service trust require plan revision.
