# Design

## Context

See [proposal](proposal.md). `MatchingLimits.registry_cases` is at most three in both service copies of `business_v3.py`; result investigations and advertised capability have the same bound. `analysis_requests.submit` applies that cap, while CSV readiness calls `app.analysis_readiness` without matching settings. This explains how upload/finalization readiness can disagree with submission; the user's exact HTTP error has not been captured.

`business_transport.py` additionally caps registry cases at 100, source records at 1,000, documents at 16, lines at 1,000, case/document expansion at 256 and case/source-row expansion at 1,000. The generated dataset has 100 invoice, ten supplier, 100 PO and 100 receipt rows: merely raising three to 100 still violates expansion guards. `BusinessPipeline` currently maps and matches each registry member for each target request, then reconciles/explains the complete registry. Every execution has a 180-second deadline. Repeated complete-context work and frozen payload size must be addressed.

Maintained bounded-analysis requirements prohibit splitting the logical reconciliation context. Existing shared-check identities, semantic replay and application-owned clearance remain mandatory. Changing legacy transport limits silently would alter existing contracts; this proposal introduces an additive versioned lane instead.

## Goals / Non-Goals

Goals: reliable CSV processing for the stated 100-invoice envelope, bounded retryable jobs, durable evidence reuse, complete-context comparisons and honest readiness. All generated price discrepancies stay visible.

Non-goals: 1,000-invoice support, more upload files, larger PDF batches, changes to AI decision authority or paid budgets, and completion of the independent 064 evaluation. The existing bounded lane remains supported.

## Decisions

### Add a versioned large-CSV capability

Introduce a new request/result/capability version and additive database migration for its orchestration receipts. Negotiate worker support before admitting large work; never send an oversized batch through the old lane. Freeze supported counts, bytes, configuration and rule/graph versions in the parent request. The first supported envelope is deliberately finite: 100 invoices, 1,000 lines, ten suppliers, 100 PO lines and 100 receipt lines in four CSVs, within existing upload bytes. Enforce expanded payload and output limits before dispatch, with explicit rejection instead of truncation.

Alternative considered: raise all constants. Rejected because it leaves quadratic repeated work, incompatible results, provider accounting and timeout behavior unresolved.

### Materialize observations once; keep reconciliation global

Use an immutable parent batch snapshot with stable case/source membership. Child matching tasks process at most three target cases per job with bounded authorized evidence, retaining candidate completeness rather than dropping references. Evidence normalization/extraction and accepted matching observations are materialized once by snapshot/configuration/case identity. Keep these receipts in the workflow/supervisor data boundary and use existing durable lease fencing and capability patterns; graph children retain no application write or credential authority.

After all child tasks are terminal, a separate deterministic reconciliation task consumes the complete validated observation registry, including explicit unknown/failed members and rejection states. It computes duplicate and shared PO-line checks globally and produces bounded per-case projections. Do not publish clearance from an intermediate child result. Reuse one complete deterministic result for import/replay rather than recomputing the full graph per target. Replay must verify receipt membership, evidence hashes, rules and derived facts without provider calls; receipt identifiers alone are insufficient proof.

Alternative considered: independent three-invoice sub-batches. Rejected because those can miss duplicate identities and shared receipt shortages across boundaries.

### Version inner stages and compact shared evidence

The owner authorized this refinement after the inner limits were identified. Add CSV-specific v2 extraction and matching boundaries and a compact reconciliation input for the new lane. Do not reinterpret old `extraction-v1`, `matching-v1` or `reconciliation-v1` wire payloads. The new CSV proposal supports up to 20,000 fields because normalized CSV repeats headers on every line; a 1,000-line invoice can produce 19,000 field observations. Keep individual raw-field, source-byte, line and reference bounds in force.

Parse and verify the four frozen source documents once per bounded stage task. Store the common verified reference set once by content/snapshot/configuration fingerprint. Case observations refer to that common set and retain their own original field citations, corrections, matching state and authoritative confirmations. Compact reconciliation serialization contains a complete member index and one shared evidence/reference section rather than serializing the same documents for every member. Semantic replay reconstructs and verifies the complete batch against original bytes; a hash alone does not establish facts. Reuse the existing deterministic rule and sentence functions after verification, without granting provider observations authority.

Boundary tests must include both 100 one-line invoices and one 1,000-line invoice, including corrupted shared evidence, omitted members and unchanged rejection of oversized legacy payloads. The stage tasks remain individually fenced and bounded; global duplicate/shared-demand checks cannot run on an incomplete local subset.

### Retain one application parent and explicit case projections

Store the immutable CSV parent once in the application database and freeze a small versioned reference for each actual analysis request. Freeze comparison-only descriptors for siblings on a single-case rerun; those descriptors cannot create or promote sibling requests. Resolve the retained parent under scoped database functions for publication and reviewer decisions. Preserve original file/normalization citations and correction authority; the new lane omits only the redundant flat snapshot provenance expansion. Existing frozen snapshots retain their original content.

The global result includes each member's extraction/matching blockers and retained advisory investigation. The application maps stable check identities and original source dependencies into a separately versioned case result, validates its own policy and sentences, and applies the existing current-versus-historical promotion fences. Result readback is cached by immutable parent identity with a finite two-parent limit. Existing progress receives observations from the case's child task and the final global reconciliation; a completed child cannot publish clearance.

### Preserve finite budgets and failure semantics

Real normalized evidence exposed repeated validation and proof-publication work
that was absent from smaller authored fixtures. Reuse validated shared evidence
within a bounded mapping operation, while validating the complete CSV boundary
and replaying every source/correction. Cache immutable global canonical result
sections by parent, preserving the existing exact SHA-256 encoding; bulk-write
the same provenance nodes and edges and reuse published shared checks. Verify
the stored SQL fingerprint against the independently computed application value.
The acceptance gate includes a case-only rerun whose frozen result races an
owner correction: it must be retained historically without replacing the
previously accepted result. These refinements do not relax provider limits or
the worker execution deadline.

Retain per-job deadlines and bounded retries; use bounded concurrency starting at two workers in local acceptance. Parent progress aggregates durable child state rather than extending a single execution deadline indefinitely. Provider supervisor reservations are atomic across the entire parent batch and authorized run. An exhausted shared allowance prevents dispatch, retains uncertain spend and produces explicit failures/blockers. Do not raise `run_requests`, `batch_requests` or spending limits to make a demo pass. Exact-match work may make zero provider calls; unresolved work must not be relabeled as a successful live investigation after budget exhaustion.

### Share capacity evaluation between readiness and admission

Return structured capacity facts/reasons from a common workload calculation, including actual active worker version and matching configuration. Readiness supplies counts and limits without creating jobs; admission repeats the check with current versions atomically. Update the UI's existing readiness panel to explain capacity/budget reasons and handle stale-readiness submission failures. Do not expose internal database paths or transport implementation names in user messages.

## Risks / Trade-offs

- Incorrect cross-task authority → one parent snapshot, global reconciliation, corruption tests and cross-group duplicate/shared-demand acceptance.
- Large derived graphs or replay overhead → separate bounded deterministic task, materialized verified facts and explicit input/output/deadline checks; measure the 100-case envelope before enabling it by default.
- Duplicate calls after restart → durable pre-dispatch reservations, lease fencing, immutable receipts and no free retry of uncertain dispatch.
- Existing budgets insufficient for ambiguous workloads → explain exhaustion without increasing authorization; offline full acceptance makes no paid calls.
- Parallel project work invalidates test runs → use an isolated checkout/snapshot and unique Compose resources; avoid concurrent memory-heavy suites on the current 4 GB Docker allocation.

## Migration Plan

1. Add contracts, database lifecycle and supervisor support while leaving large-batch admission disabled.
2. Deploy backend, workflow and import verifier together; advertise the new capability only after compatibility checks.
3. Pass boundary/security/regression tests and the isolated 100-invoice offline journey, including interruption and correction races.
4. Enable the new lane for new CSV submissions. Keep previously frozen requests on their original versions. Existing finalized evidence can be submitted with a new analysis command if otherwise eligible; no re-upload is required solely for capacity.
5. Roll back by disabling new admission and draining/fencing current jobs. Retain immutable snapshots, receipts and historical publications; do not downgrade away accepted evidence.

No live run or budget increase is part of deployment. No backlog story number has been allocated to this new scope.

### Pin transport selection through rollback

Keep subsequent reruns on the batch's original transport. A batch with legacy
requests must not switch to CSV publication and collide with existing shared
finding proofs. A CSV batch must not fall back to legacy publication when the
admission flag is disabled. Scoped lane inspection informs readiness and the
transactional submission functions repeat the guard after idempotent replay.
Disabling admission retains frozen jobs and scoped accepted history.

### Separate verifier duration from execution deadlines

The four-GB local acceptance stack publishes validated case results serially
through the existing application ownership fences. A fixed 30-minute browser
wait can expire while a healthy 100-case batch continues to publish. Give the
browser verifier a finite 60-minute total wait and the orchestration command
80 minutes, and support fresh-session readback of the same retained batch.
These verifier waits do not change application execution limits or spending.
Hash the immutable parent once inside each receipt-membership operation, then
verify every receipt against that computed value; retain complete independent
source replay and all scope/member checks.

### Bound CSV observation separately from legacy progress

The full workload exposed the legacy progress table's three-generation bound.
CSV jobs poll across more leases before global results become available. Store
an internal CSV lane marker guarded against the immutable request membership,
allow at most 1,000,000 CSV generations, and require the supplied generation to
match current fenced ownership. Legacy projections retain generations 1–3.
Neither lane changes the progress wire schema or business-outcome authority.

Select a finite 60-minute observation window for CSV application requests;
legacy requests retain 30 minutes. Source validation and publication of 100
case projections can outlast matching on the four-GB local stack. This window
does not reset provider attempts, spending or completed receipts, and leaves
workflow child leases, three-attempt limits and 180-second execution deadlines
unchanged. Verify generation four, forged-generation/lane denial and both
window selections on fresh real databases before rollout.
