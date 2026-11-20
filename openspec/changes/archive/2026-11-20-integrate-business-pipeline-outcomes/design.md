# Design

## Context

See [proposal](proposal.md) for motivation and scope. Current integration seams:

- [039 source transport](../../../../backend/SYNC.md) freezes `durable-business-v1` / `application-source-v1` envelopes. `sync_import` stores immutable results; `sync_pending_promotion` lists work without granting acceptance authority. `xs_sync` cannot call the baseline outcome helper or update cases directly.
- [045 durable execution](../../../../tasks/xSyncrAI-045.md) uses `workflow.jobs`, a supervisor and isolated child. `durable_store.py`, `durable_worker.py` and `durable_child.py` currently parse only skeleton requests. The worker strips credentials from its child environment. `wf_0002` also limits stored output to 4 MiB, below the business transport's 32 MiB response cap.
- `ExtractionRunner`, `MatchingRunner`, `ReconciliationRunner` and `ExplanationRunner` exist separately. Matching/reconciliation/explanation replay upstream evidence, and default runners create their own budgets unless supplied one. Standalone results deliberately retain `production_eligible=false`.
- `backend/src/sync_mapping.py` validates source/provenance membership, rejects non-null provider metadata and permits only explanation ID lists. That cannot carry 049's complete claims and sentences. `case_inspection.py` reads normalized accepted-result/check/shared-participation/provenance tables, not the transport JSON alone; its queue type mapping predates several delivered rule names.
- [Maintained architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md) keeps outcome authority in the application. [Task-index demo scope](../../../../tasks/README.md) already defers persistent PDFs/client intake. Applicable [mock](../../../../mocks/index.html) flows are Batches processing versus review, queue classification, case comparisons/checks/citations, and correction/rerun history; PDF previews are not application extraction evidence.

## Goals / Non-Goals

**Goals:** Meet the three [delta specifications](specs/analysis-persistence/spec.md) with a real recoverable path and independently enforced application acceptance policy. Keep historical bytes, distinct identities and current-state fences reviewable.

**Non-Goals:** Do not generalize the rule engine or provider configuration, infer amendment authority from emails, expose reviewer mutation controls, or use evaluation labels in execution. Existing standalone false-eligibility contracts remain unchanged. Accepted application reconciliation is synthetic POC behavior under an explicitly installed policy, not a production-reliability claim.

## Decisions

### 1. Add a typed business variant to the existing durable queue

Use the existing workflow queue/lease machinery with a persisted job kind and supported transport version. Add typed business enqueue/status handling under the existing internal business routes and route claimed jobs to the appropriate isolated child protocol. A request UUID is globally immutable within the workflow queue: a same-UUID cross-kind or changed-envelope submission conflicts. Preserve original skeleton endpoints, payloads and status behavior. Do not enqueue the business envelope as a skeleton request or add a parallel queue service.

Business capability is available only when enabled, the compatible schema and pipeline versions are installed, and a fresh worker advertises business support. A skeleton-only heartbeat cannot satisfy this. Persist business status/result independently of browser lifetime. Reuse 60-second leases, independent 20-second renewal, three executions and 5/15-second retry delays; all transition checks include actual expiry after lock acquisition. Review and fallback are completed results, not retry candidates.

Alternative: a second queue would duplicate recovery, reset and fencing logic. Simply switching the skeleton runner would break retained jobs and old clients.

### 2. Use a versioned adapter over complete frozen application context

Introduce `durable-business-v2`, `application-source-v2`, and `business-pipeline-v1` as the integrated allowlisted variant. New dispatches use v2 only with explicit compatible capability. Never rewrite an already frozen v1 envelope, snapshot, request UUID or result. Retained unsubmitted v1 business envelopes remain inspectable with a safe unsupported/legacy status; an explicit owner rerun can create a new request using v2. v1 stored results remain unpromoted. Historical skeleton and diagnostic releases stay unchanged.

The adapter builds one extraction/matching entry for every frozen registry invoice, not only the target request. It uses supplied bytes, normalized source records/rows and bindings, authoritative completeness, correction commands and confirmed links. Preserve a reversible mapping between engine field paths/line keys and application source-row/line UUIDs. Repeated printed line numbers remain separate rows with structural findings. Distinct occurrences remain distinct even for equal bytes. Missing tax and other values remain unknown. Reject an unrepresentable structure explicitly; never drop it to fit a successful result.

Each per-case job evaluates the same full registry/reference snapshot and projects its target outcome while retaining shared facts. Do not use the target request UUID as a shared-finding namespace. Canonicalize shared IDs with the existing snapshot/rule/type/subject UUIDv5 contract and stable application PO-line subjects. Stable semantic provenance IDs for shared facts must not depend on target request, iteration order or timestamps. Preserve explicit participation and reference bindings; identical findings from separate jobs must compare equal.

Alternative: analyzing only the target invoice would silently undercount cumulative demand and duplicate uncertainty. Sharing mutable per-batch work introduces a new coordinator unnecessary for the bounded POC.

### 2a. Freeze rejection authority in future application snapshots

Approved by the user during apply: extend the application snapshot publisher through a forward migration to include a closed rejection record for each rejected registry member: decision UUID, actor UUID, authority reference, recorded timestamp and rationale, correlated to that organization/case. Derive it only from the persisted reject decision, and reject publication if a rejected case lacks consistent authority. Freeze this record at publication under existing case/batch locks; dispatch must never fetch a newer mutable decision to fill a historical snapshot. Existing snapshots and requests stay byte-for-byte unchanged. A legacy snapshot with a rejected member but no frozen authority fails mapping explicitly; an authorized new rerun creates a fresh snapshot. Non-rejected legacy members need no invented rejection record. This adds no reviewer mutation API.

### 3. Compose delivered runners under one execution owner

Create a business orchestration graph that resolves the envelope, builds extraction/matching entries, reconciles the full registry, explains canonical findings, maps the result, and validates it. Use the actual delivered runners and replay validators, with one shared `Budget` supplied to every nested operation. Include mapping, repeated replay and serialization in the same 180-second execution deadline; the supervisor supplies the independent wall-clock kill/reap boundary. No stage resets provider counters or deadline.

The deployed v2 variant is deterministic and credential-free: CSV/EML reuse needs no model, matching is exact-first, explanation uses 049's renderer. Model/prompt versions are explicitly null, with stage/renderer versions recorded. The wire metadata can represent actual stage-specific model/prompt records for future supported variants; non-null metadata in this deterministic-only variant is rejected. Offline adapter/fallback tests preserve 049 semantics; this plan does not activate a real provider or pass keys into the child.

Alternative: invoke each CLI independently with new budgets would permit deadline/call multiplication and make identity validation harder. Leaving nested replay unconstrained is also unacceptable.

### 4. Preserve rich output and validate the mapping independently

The new result retains envelope/request fingerprints, pinned configuration and rule-definition fingerprint; complete canonical check keys, status/category/codes, exact compared values, applicability/tolerance; blockers; confirmation and correction references; source and derived DAG; canonical findings/sentences and per-case indexes; and actual stage/version/attempt metadata. Keep `production_eligible=false` as an advisory standalone limit; application policy does not use that field as a grant. A separate execution-kind/version field distinguishes the real supported pipeline from a demonstration.

Workflow final validation replays deterministic facts and verifies rendered sentences, required coverage and mapping round trips before it commits completed output. The application independently validates identity, source/correction authority, DAG, participants, supported version/method and policy coverage before storage/promotion. It does not import workflow implementation modules. Pure application validation fixtures must include actual generated v2 envelopes/results, alongside corrupt-output cases; a permissive contract peer cannot prove business correctness.

Retain existing input limits (16 MiB encoded, 10 MB source, 100 cases, 16 documents, 1,000 expanded rows/lines and 256 expanded documents), 32 MiB wire output and the stricter stage limits. Add a separate 32 MiB business child/result cap through a forward workflow migration, preserving the 4 MiB skeleton cap. Reject effective overflow before acceptance where derivable and at bounded serialization/storage otherwise. Do not silently truncate or split shared context. Test wire versus PostgreSQL JSON serialization overhead explicitly.

Alternative: flattening explanations to check IDs loses grounded sentences; merely checking citation membership permits altered facts. Increasing all skeleton limits would change an unrelated released boundary.

### 5. Install a closed application clearance policy

Use the existing explicitly provisioned immutable `fixture-v0.1-zero-v1` rule definition and a versioned application evaluator for integrated coverage. Do not silently revise its definition or auto-install it at startup. Enforce exact supported definition/fingerprint, supported execution kind and independently derived expected coverage over the frozen evidence structure.

Coverage uses canonical keys (type, scope, stable subject and participants), not the returned list as its own manifest. Mandatory invoice checks include structure, required fields, supported currency, supplier identity, PO link, total arithmetic and duplicate detection. Every retained line needs required fields, line arithmetic, PO-line link, unit compatibility, unit price comparison, receipt coverage and PO ceiling through the proper shared or unresolved-line scope. Input/structure/reference findings add their policy-defined observations. Derive diagnostic obligations from frozen normalized findings/corrections and validated mapped facts; validate target/registry cardinality and match completeness. Unknown or contradictory observations, missing keys, duplicate keys and mismatched participation are invalid results. Freeze this coverage catalogue with the evaluator version and cross-check it against actual 048 outputs; do not invent a parallel arithmetic engine in the backend.

The application outcome is `auto_cleared` only when all required gates are completed/pass, required links confirmed, blockers absent and authority current. Fixture-v0.1 has no `not_applicable` bypass. A structurally complete valid result with fail/unevaluable or unresolved gates becomes `awaiting_review`; malformed/incomplete coverage is an import failure preserving any previous accepted result. Workflow flags, model confidence or explanation wording do not determine this choice. No path produces `human_resolved` or payment authority.

Alternative: `all(check.result == 'pass' for check in supplied_checks)` accepts empty/partial output and is unsafe. A single workflow clearance flag delegates the application's authority.

### 6. Promote stored results with durable scheduling and atomic fences

Extend the existing sync process with a separate bounded promotion loop so restart recovers stored v2 results even when no HTTP deliveries remain. Persist per-result promotion state, claim generation/token, next attempt and sanitized error; lease renewal/loss follows existing sync discipline. Treat legacy v1 rows as ineligible terminal history rather than repeatedly scanning them. Derive the candidate outcome with application validation outside long database transactions, bound to the immutable result/envelope/evaluator fingerprints.

Add narrow security-definer read/claim/promote/fail helpers through a forward app migration. They accept only a stored immutable supported result and its validation binding, never arbitrary caller-supplied outcome/payload. Keep the baseline generic import helper revoked from `xs_sync`; do not grant direct outcome writes or owner/migration credentials. The trusted sync runtime runs application validation; the guarded helper independently enforces supported evaluator, result binding, mandatory coverage/pass predicates and current authority. Treat a compromised service credential as a privileged application boundary, not cryptographic proof of semantic execution.

Use common writer lock order: organization authority, batch, affected cases in UUID order, then promotion/delivery rows. Recheck claim expiry after locks; active request, expected case version/input revision, snapshot/context generation, selected policy/fingerprint, evidence admission/security and authoritative decisions must still match. Security revocation and policy changes must serialize with this authority check using the same owning-row locks. Reuse 039 authority helpers only after verifying that their lock protection covers the entire promotion transaction. No network or full replay runs under these locks.

In one transaction write accepted `analysis_results`, normalized case and PO-line checks, participants, issue observations, field/derived provenance, explanation storage, outcome/currentness, final promotion disposition and history. Increment case concurrency version once. Shared identities/content deduplicate with uniqueness constraints; conflicts roll back the whole acceptance. Preserve original snapshots and transport results. Obsolete valid output receives historical disposition; rejected cases never reopen. A repeated completed promotion returns its existing accepted identity before comparing the version changed by its own acceptance. A failed unchanged rerun leaves previous accepted state current.

Alternative: call the baseline import helper with a caller-provided outcome would bypass the new coverage/security boundary. Promoting only immediately after HTTP import would strand stored results after a crash.

### 7. Project accepted data into the existing workspace

Normalize accepted output into the tables consumed by existing case inspection; audit actual current migration constraints instead of copying historical reference DDL. Map current rule codes to queue issue types, including unit price, PO quantity ceilings, missing links/fields, duplicates and unsupported inputs. Do not classify issues from explanation prose or duplicate shared exposure totals.

Publish additive/versioned read components and independent consumers for any needed grounded explanation and metadata access; preserve existing released shapes. Provide bounded scoped explanation/claim references and renderer metadata through accepted-analysis inspection, with source/correction navigation using existing authorized evidence APIs. Extend the existing read-only case display only as needed to show this returned explanation and actual checks; reviewer controls/full 058 workspace stay deferred. Preserve loading/error/empty states and organization-change cancellation.

Batches must distinguish workflow completion, outcome-pending promotion, accepted review/clearance, historical output and safe failure. Browser closure cannot stop execution. Validate the Batches/queue/case mock flows with real CSV evidence; state the PDF correction gap explicitly. Overview and reporting counts remain with 042/053, and full connected acceptance remains 069.

## Risks / Trade-offs

- Repeated full-registry computation and replay can exceed deadline/output bounds → preserve conservative caps, benchmark multi-case examples in the disposable harness, fail explicitly and report the supported intersection; do not silently weaken complete context.
- Shared finding/provenance identity can depend on target metadata → use stable snapshot/subject bindings and equality tests across separate jobs and reversed iteration orders.
- Engine checks include conditional diagnostics → version an independently tested coverage catalogue and reject unsupported combinations instead of treating omitted checks as pass.
- Policy/security edits can race promotion → verify lock serialization with real competing database transactions and lock-wait expiry tests.
- 045/047 and upstream intake/case stories still have pending review → run actual interface/regression checks without altering their statuses or treating task checkboxes as acceptance.
- A transport upgrade can strand retained v1 business work → retain it visibly, reject promotion, document explicit owner rerun; never rewrite stored identities/bytes.
- Mock PDF flows exceed deadline scope → keep the existing readiness blocker and separate extraction demonstration explicit; do not claim full PDF MVP delivery.

## Migration Plan

1. During apply, allocate the next free app/workflow revisions (expected after `app_0015`/`wf_0002`; recheck concurrent work). Add frozen SQL/catalogs and populate-safe defaults for legacy jobs/results. Preserve all published migrations and releases.
2. Add v2 internal/read contracts and pinned independent consumers; test disabled and mixed-version compatibility before activation. Keep v1 historical inspection and skeleton contracts.
3. Explicitly upgrade the selected disposable target first, install/select the supported immutable organization policy through the existing operator command, then start compatible worker/API/sync images. Ordinary startup never upgrades/provisions.
4. Verify empty and populated upgrades, role isolation, business/skeleton coexistence, source mapping, bounded output, promotion races and real owner CSV/EML browser flow. Record evidence and supported limits in task/service documentation.
5. For an authorized retained-target rollout, stop/fence affected workers, explicitly upgrade each independent history, deploy compatible services and verify capability before allowing new v2 dispatch. A partially upgraded deployment stays unavailable for business work.
6. Roll back activation by disabling v2 dispatch/execution/promotion and stopping/fencing consumers; keep retained data and use compatible readers/forward repair. No populated downgrade, result deletion, automatic rerun or deployment is authorized by this plan.

## Open Questions

None blocking planning. Revision numbers and the next HTTP release number must be allocated against repository heads during apply; the required compatibility and rollout behavior is fixed above. The proposed deterministic owner-only scope follows existing delivery guidance and remains subject to review of this plan.
