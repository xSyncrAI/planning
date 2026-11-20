# Tasks

## 1. Business transport and immutable mapping

- [x] 1.1 Add closed `durable-business-v1` submission/status/result and capability contracts with exact aggregate limits and independently pinned consumers; verify schema examples, forbidden fields, bounds, unsupported versions and unchanged skeleton/diagnostic contracts through aggregate contract checks.
- [x] 1.2 Implement snapshot-pinned immutable source hydration, bounded hash-verified original evidence access, the pure hydrated snapshot mapper and reverse source/line lookup; verify real 038-produced CSV snapshots, exact decimals, missing fields, repeated line numbers, distinct occurrences, correction/link lineage, full registry/rejection context, correction command authority, missing/ambiguous lineage rejection, current security authority on replay and deterministic fingerprints without mutable business-context reads. Document private read-only evidence access.
- [x] 1.3 Add authenticated business capability/routes that safely report unavailable without enqueue when the 050 executor is absent; verify invalid credentials, unavailable capability and skeleton compatibility, and document the supported mapping/capacity and 050 handoff in the owning HTTP/workflow guides.

## 2. Application persistence and ownership

- [x] 2.1 Add forward migrations for immutable mapped envelopes, transport results/shared checks and bounded observations; verify clean/populated upgrades, frozen catalog parity, immutable replay/conflicts, explicit deployment, empty downgrade/re-upgrade and populated downgrade refusal in disposable PostgreSQL.
- [x] 2.2 Add controlled delivery claim, renewal and transition functions with generation/token/expiry fencing and runtime permission isolation; verify concurrent claims, skip-locked behavior, expired/replaced ownership including expiry while waiting for locks, and denied direct writes.
- [x] 2.3 Persist retry/deadline/action state and process heartbeat; verify interrupted claims recover without remapping bytes or resetting budgets, and document schema prerequisites, lease/retry defaults and retained-history rollback in backend operations guidance.

## 3. Reliable sync transport

- [x] 3.1 Add a separate sync entry point with bounded HTTP/DB resources and independent renewal; verify HTTP runs outside transactions, response bounds, trusted-origin URL construction, disabled redirects, shutdown cancellation and stopped-worker readiness.
- [x] 3.2 Implement stable submission retries, polling and terminal classification against a disposable HTTP contract peer; verify lost acceptance, 404 recovery, transient timeouts, payload conflicts, unsupported capability, exhausted submission/observation budgets and restart retention using the same UUID/envelope.
- [x] 3.3 Publish safe processing projections only for the active request without changing its concurrency fence; verify queued/running/failed progression, superseded request isolation and unchanged-rerun accepted-state preservation, and document safe error codes and explicit rerun recovery.

## 4. Atomic guarded import and outcome boundary

- [x] 4.1 Implement strict result correlation and semantic lineage checks; verify foreign tenant/citation/participant rejection, fingerprint and version mismatches, invalid execution/check combinations, result byte conflicts and safe bounded rejection evidence.
- [x] 4.2 Implement transactional immutable storage and shared-finding deduplication with authoritative-state locks; verify repeated import and crash-after-commit replay, conflicting shared content rollback, multi-invoice shared exposure and no duplicate result/check/event effects.
- [x] 4.3 Implement stored-unpromoted/historical dispositions and the durable pending-promotion interface for 050; verify corrections, sibling context/policy changes, replacement requests and authoritative decisions win races, with no accepted pointer/freshness/outcome changes before policy integration. Document the adapter contract and revalidation requirements.

## 5. Owner execution feedback

- [x] 5.1 Extend scoped application inspection/contracts with bounded execution counts, per-request state, superseded identity and import disposition; verify pagination, role/tenant denial, mixed-state aggregates, restart recovery and absence of raw payloads/credentials/private paths.
- [x] 5.2 Replace fixed queued feedback with application-only status refresh in the batch workspace; verify pending/running/failed/completed and unavailable states, outcome-pending wording, identity/unmount response fencing and preserved batch-filtered View cases navigation. Capture synthetic browser evidence against the Batches mock and document simulation-versus-runtime behavior.

## 6. Configured environment lifecycle

- [x] 6.1 Activate sync with runtime-only application and service capabilities in Compose; verify mounts, disabled host diagnostics, compatible schema checks, process/capability readiness and preserved skeleton execution, and document startup/stop, explicit upgrades and unavailable-050 troubleshooting.
- [x] 6.2 Add sync to owned demo lifecycle/reset journaling; verify outstanding HTTP quiescence, old-target fencing, stop/start retention and neighboring-resource preservation in disposable projects, with corresponding lifecycle documentation.

## 7. Integration and review evidence

- [x] 7.1 Run service checks, aggregate HTTP contract checks and disposable database verification for the integrated change; verify 038 publication/correction regressions and all dispatch/import races, recording actual commands, results and material limitations in the story task.
- [x] 7.2 Run isolated Compose/browser acceptance through real 038 start and sync recovery against the explicitly labeled contract peer, plus real unsupported-business capability behavior; verify browser-close independence, process restart, mixed results, rejected corrupt output and retained prior outcomes without claiming live business reconciliation.
- [x] 7.3 Run existing connectivity smoke, affected localdev lifecycle checks, strict OpenSpec validation, backlog consistency and changed-document link/diff checks; update story/task/index consistently with verified scope and hand off the published interface and remaining connected-demo checks to 050/069.

## Workflow follow-up

- User reviews implementation evidence before separately requesting archive or deployment to a selected retained target.
- 050 connects the durable business executor to 046–049 and installs application outcome policy; 069 verifies the real connected demo. Neither starts automatically from 039.
