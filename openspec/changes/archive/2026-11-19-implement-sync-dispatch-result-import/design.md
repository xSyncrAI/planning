# Design

## Context

See [proposal](proposal.md) for motivation and [requirements](specs/analysis-persistence/spec.md) for observable behavior. 038 commits `application-analysis-v1` requests pointing to shared immutable snapshots and pending `app.analysis_deliveries`. Existing deliveries have state, attempts, next eligibility and lease fields; results are immutable and unique by request. They do not yet have a mapped transport, sync consumer or guarded import API. `frontend/src/intake/AnalysisStart.tsx` currently displays fixed queued feedback after a receipt.

045's `RunSubmission`, `DurableStore` and child supervisor support only `durable-skeleton-v1`, whose pack/rule identifiers differ from 038. The 048 contract consumes a complete registry and produces shared checks. 046–049 have independent commands and replay validation, not one durable runner. The active 045 delta adds guarantees not yet synced to maintained specs; preserve that implementation and its independent transport. The unrelated active intake-inbox change is outside this story.

## Goals / Non-Goals

**Goals:** Reproducible mapping, transport recovery, idempotent result storage, atomic eligibility checks, truthful owner progress and an explicit interface for 050.

**Non-Goals:** Execute or wire 046–049, invent reconciliation output, install clearance policy, implement reviewer commands, widen 038's owner CSV eligibility, or silently change accepted input limits. 039 can verify import with disposable contract fixtures; connected-demo business completion remains pending 050 and 069.

## Decisions

### 1. Separate versioned business transport with a frozen mapping

Add an independently released `durable-business-v1` envelope/result family and authenticated capability inspection to the workflow HTTP boundary. Prefer separate `/internal/v1/business-runs` submission/status routes so the existing skeleton route and consumer remain unchanged. In 039 production routes validate authentication/capability and return explicit `business_pipeline_unavailable` without enqueue when the 050 executor is absent. Do not install a fake executor or advertise execution readiness. 050 supplies actual queue/child integration against this contract. A disposable HTTP peer implements the contract for 039 recovery tests.

Keep one per-case logical workflow job per application request UUID; each envelope contains the target plus the complete frozen registry/reference context, all member revisions and effective correction/link/rejection evidence needed for shared reconciliation. Shared business context must not be reconstructed from mutable current tables. Hydrate missing original source data only from snapshot-pinned immutable source records/rows, normalization references and correction commands/operations selected by the frozen revision. Read original evidence through a narrowly scoped sync capability and private read-only volume; require current admitted/security authority and exact frozen document hash. Freeze source identities, normalized row/group mappings, original bytes, effective correction authority and the reverse stable-line map into the canonical envelope before dispatch. Never rewrite existing 038 snapshots or fetch current business values. Missing or ambiguous lineage fails closed. Recheck authority before each send, including replay. This source-hydration revision was explicitly authorized by the user after apply discovery. Pin the mapping version, application request and snapshot fingerprints, rule definition fingerprint, source schema and target graph family. Persist the canonical mapped envelope/fingerprint once before the first HTTP call. Use stable array order and exact decimal strings; do not rename `procure_to_pay` or fixture policy versions into skeleton identifiers.

Mapping table:

| Application input | Business envelope / result invariant |
| --- | --- |
| Request UUID, organization, batch, target case | Unchanged logical identity, independently validated on acceptance/status/result |
| Case revision UUID/input revision, expected case version | Distinct input identity and command concurrency fence |
| Snapshot UUID, context generation and fingerprint | Full registry/reference context, all member revisions and context identity |
| Configuration/rule definition | Exact pack, rule, evaluator versions and definition fingerprint |
| Source records, stable line UUIDs, provenance | Explicit mapping to workflow source/line identities with reverse lookup; no hash-based occurrence merge |
| Effective values and correction/link authority | Exact values, missing values and immutable lineage; never synthetic parser defaults |
| Shared checks | Context/rule/scope/check identity and complete participating cases/lines |
| Result execution, checks, versions and provenance | Closed supported result, correlated to envelope; no authority granted by eligibility flags |

Validate the normalized CSV invoice/reference shapes published by 038 against the new transport with real generated snapshots, including repeated line numbers and missing fields. Published 038 allows larger batches than existing 048 aggregate limits; define the transport's supported aggregate as the intersection of actual 046–049 bounds and 038 bounds. Count complete context, not just target case. Exceeding that intersection terminates with `workflow_capacity_exceeded`, leaving original requests intact. Never split shared context, silently discard invoices or repeatedly send bodies that cannot fit. Publish exact numeric transport limits in contracts during implementation using the inspected runner limits and verify boundary examples. Raising business runner capacity belongs to a separate authorized change.

Alternatives: a batch job would require changing 038's retry/result identity and coupling unrelated per-case reruns; target-only context loses shared demand. Repeated full context is more costly but preserves semantics and existing request ownership. Caching/deduplicating execution can be added later without changing results.

### 2. Short claims and stable retries

Run a separate backend-image process, with a small bounded connection pool and HTTP client, not a FastAPI background task. Add a forward application migration for immutable mapped envelopes, sanitized delivery observations and search-path-safe privileged claim/renew/transition/import functions. Runtime gets only scoped reads and controlled execution, not generic result/case writes. Validate schema head before claims; do not edit app_0001, app_0014, reference DDL or frozen catalog history.

Claim due deliveries using short transactions with skip-locked behavior, fresh token and generation, and a 60-second lease. Renew every 20 seconds independently of HTTP. Enforce ownership and actual expiry after acquiring write locks on every transition. HTTP connect/read operations are bounded to 5/20 seconds, response size to the released contract cap, and redirects disabled. Construct status URLs from the configured trusted origin and request identity; never follow arbitrary response URLs or forward credentials to another origin.

Submit stable canonical bytes with request UUID identity. Timeout or lost response retries the same request; 409 changed payload is terminal. Up to five submission attempts use 5/15/30/60-second backoff; exhaustion is explicit. Poll every five seconds with a 30-minute persisted observation deadline from first submission attempt, also covering prolonged unknown acceptance. Transient polling failures do not consume workflow execution attempts. A status 404 after uncertain submission permits same-identity resubmission within remaining budgets; terminal, corrupt and unsupported responses do not. Store attempt count, next action, timestamps and safe codes; no raw exceptions, inputs or secrets in routine status/logs. No automatic new request or manual-retry UI is introduced. An explicit owner rerun uses 038's existing command.

Process running/failed updates must not advance business concurrency or invalidate their own original expected-version fence; they are observational fields gated by active request. An obsolete request can finish transport bookkeeping but cannot change current processing. Network operations occur outside every database transaction. Lost/unconfirmed ownership stops further publication.

### 3. Store once; promote only through current application authority

Before import, independently validate the released closed response and canonical result fingerprint, request/tenant/batch/target identity, snapshot and all input/context/policy versions, source/line membership and lineage. Do not trust a workflow-provided digest or `production_eligible` flag alone. Reject unsupported graph/model/prompt representations, impossible execution/result combinations, foreign participants, and conflicting shared-check content. Record bounded safe rejection metadata; never retain arbitrary unvalidated payloads as accepted results.

The import transaction locks shared organization/batch context and case authority in the order used by 038/corrections, then validates delivery ownership, active request, expected case version, input revision, context and active policy. Use unique request identity and canonical shared-check keys/fingerprints for exactly-once storage effects; shared collisions with differing content reject the transaction. Same-result replay has no duplicate result/check/event effects. A different result for the same request is a terminal integrity conflict.

Use additive immutable transport-result storage with a disposition separate from authoritative `accepted_result_id`. Valid output is stored once as `stored_unpromoted` when no 050 adapter exists; outdated valid output is historical. Do not put an unpromoted result in `app.analysis_results` with `accepted` disposition or mark accepted freshness current. 050 will install the application-side policy adapter and atomically create authoritative analysis/check/outcome records and update the accepted pointer using the same fences. Specify a durable pending-promotion scan so 050 can reconsider still-current stored results without reexecution; obsolete results remain historical. Current policy absent or changed can never silently become clearance.

Workflow execution completion is distinct from import disposition and outcome. A successfully stored valid result permits completed processing for the current request without implying accepted analysis. Transport validation failure is processing failure, not a failed business check. Previous accepted outcome/freshness survives an unchanged failed rerun. Newer corrections, context changes, reruns, rejection and reviewer decisions always win. Recheck all context participants before promotion so a sibling edit cannot leave a stale shared check apparently current.

Alternatives: directly assigning accepted pointers grants 039 business authority; using only case input revision misses shared-context and decision races; upserts violate immutable result history.

### 4. Durable scoped owner feedback

Extend authorized receipt/request inspection with a bounded execution projection: per-request pending/running/failed/completed, import disposition, safe last error and observation timestamps; provide submission totals by state and superseded count. Counts describe the submission's historical requests, while active case processing is separately identified. Never call a whole batch completed while requests remain pending or running; mixed terminal states display explicit completed/failed counts. Expose `result_stored` and `outcome_pending` distinctly where applicable.

Use existing organization-explicit routes and authorization, opaque pagination and safe errors. Poll only the application API while the batch view is active, stop on unmount/identity change, discard late responses and offer refresh/outage feedback without starting a second request. Extend `AnalysisStart.tsx` and the Batches workspace using Material UI conventions and retain View cases with batch context. Relevant prototype reference: `mocks/index.html` Batches Processing complete and View cases flow, plus `mocks/README.md`. Its fixed complete badge is simulated; real intermediate states follow 039 acceptance, and completed does not mean cleared. Review screenshots for mixed progress, outage and terminal feedback.

### 5. Environment and contract compatibility

Configured Compose starts one sync process with application runtime DB configuration and the existing private service credential; no direct workflow DB, migration/admin credential or browser secret is required; sync receives a private read-only evidence volume for hash-verified hydration. Capability status separates live process, compatible app schema, workflow API and business executor. Missing 050 capability is explicit unavailability, not a healthy reconciliation demo. Preserve database-free host diagnostics, original skeleton endpoints, workflow worker and current private profiles.

Include sync in owned demo reset stop/journal/restart ordering and quiesce outstanding network work before target replacement. Never let old requests reach replacement state. Keep ordinary stop/start data retention and isolated verification ownership. Publish additive workflow and application HTTP candidates, pinned independent consumer copies and compatibility checks through existing contract tools; do not mutate released historical files.

## Risks / Trade-offs

- Full context per case increases bytes and work → enforce explicit aggregate limits; retain one shared finding identity and reject inconsistent copies.
- 050 is not implemented → 039 verifies infrastructure against disposable contract peers and reports unavailable capability in the real environment; no connected-demo completion claim.
- Concurrent changes across cases can make shared results stale → validate context generation, all frozen participants and policy within promotion locks.
- Retry budgets can stop recovery during a long outage → expose stable terminal errors and preserve history; owner may explicitly request a new rerun.
- Active 045 and unrelated intake work may move schema/contracts → resolve current heads at apply, add forward revisions and rerun compatibility gates without editing other change scope.

## Migration Plan

1. Implement additive contracts and migrations; verify clean and populated-head upgrades, catalog snapshots, permissions and rollback of failed preflight in disposable databases.
2. Explicitly upgrade only a selected environment before enabling sync. Startup never migrates; existing requests map lazily and immutably, unsupported ones remain inspectable with errors.
3. Enable configured sync and verify submission/poll recovery with a disposable contract peer. The ordinary environment reports unavailable business execution until separately implemented 050 is enabled.
4. Roll back activation by stopping sync and disabling its flag, preserving requests, envelopes, observations and results. Populated schema downgrade is refused; use forward repair. Empty downgrade/re-upgrade is harness-only.
5. Handoff the published transport, unpromoted-store/promotion boundary, shared-check invariants and verification fixtures to 050, then connected verification to 069.

## Open Questions

No blocking product decisions remain. Exact additive migration/release numbers follow repository heads during apply. Any change to per-case identity, supported input scope, shared-context completeness or outcome authority requires plan revision.
