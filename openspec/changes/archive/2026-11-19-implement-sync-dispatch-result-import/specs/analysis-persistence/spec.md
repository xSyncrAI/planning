# Spec Delta

## ADDED Requirements

### Requirement: Explicit application business transport
Application dispatch SHALL map verified immutable snapshots to a closed versioned business envelope with request, tenant, case, revision, context, policy and evidence identities. Unsupported versions, capacity or mappings SHALL fail explicitly without omission, coercion or fallback to diagnostics or skeleton execution.

#### Scenario: Frozen CSV application snapshot
- **WHEN** a supported owner request is dispatched
- **THEN** its envelope preserves exact values, unknowns, source occurrences, citations, effective corrections, relationships and complete frozen registry/reference context with verifiable fingerprints

#### Scenario: Unsupported capability
- **WHEN** the workflow lacks the business transport or the snapshot exceeds its supported bounds
- **THEN** safe status identifies capability or capacity failure without sending a skeleton request, truncating context or claiming completed execution

### Requirement: Stable application delivery recovery
Dispatch SHALL persist its canonical mapped envelope before network submission and reuse the request identity and bytes on retries. Short durable claims and expiring ownership fences SHALL protect every delivery transition. No network call SHALL hold a database transaction. Restart SHALL recover pending submission and polling work.

#### Scenario: Acceptance response lost
- **WHEN** workflow acceptance commits but its response is lost and the sync process restarts
- **THEN** retry recovers the same workflow job without a changed envelope or duplicate logical execution

#### Scenario: Claim expires during network wait
- **WHEN** an old sync process returns after its delivery lease expires or is replaced
- **THEN** it cannot publish delivery, processing or import effects, even if its database write waited on a lock

### Requirement: Bounded dispatch and polling failures
Submission retries SHALL use bounded backoff and attempt budgets. Polling SHALL distinguish unavailable status from terminal execution failure, use bounded intervals and an overall observation deadline, and preserve durable diagnostic state. Invalid contracts, identity conflicts and unsupported capability SHALL NOT be retried as transient execution errors.

#### Scenario: Temporary workflow outage
- **WHEN** submission or polling encounters a transient timeout
- **THEN** work is durably rescheduled without invented completion or a new request identity

#### Scenario: Execution fails or observation expires
- **WHEN** workflow reports terminal failure or the observation budget expires
- **THEN** the current request exposes a stable safe processing error without an ordinary business-check failure or changed previous accepted outcome

### Requirement: Validated atomic application result import
Import SHALL validate transport and result versions, fingerprints, request/tenant/case identity, input/context/policy versions and evidence lineage before persisting immutable results. Import effects SHALL commit once with delivery state and attributable history. Conflicting bytes for an already imported request SHALL be rejected without replacing its result.

#### Scenario: Repeated result after crash
- **WHEN** result persistence commits but the sync process crashes before observing success
- **THEN** recovery has no duplicate result, shared check or history effects

#### Scenario: Foreign or corrupt result
- **WHEN** a result has a foreign citation, altered fingerprint, unsupported version or mismatched request or policy
- **THEN** import records safe rejection evidence and cannot mutate accepted case analysis or outcomes

### Requirement: Current authority fences result promotion
Promotion SHALL revalidate the active request, case concurrency and input revisions, shared context, policy and authoritative decision state atomically. Valid late output SHALL remain historical. Processing changes SHALL NOT invalidate their own request fence or overwrite newer edits, decisions or accepted outcomes.

#### Scenario: Correction or rejection races import
- **WHEN** evidence, shared context, policy, active request or an authoritative decision changes before import commits
- **THEN** old output cannot replace the current accepted analysis, close or reopen the case, or clear stale state

#### Scenario: Unchanged rerun fails
- **WHEN** an unchanged rerun fails dispatch, execution or validation
- **THEN** processing failure is visible while the prior accepted analysis, freshness and outcome remain intact

### Requirement: Shared result identity and outcome handoff
Transport and import SHALL preserve shared checks by immutable analysis context, rule, scope and check identity with explicit participants. Processing completion SHALL NOT grant business outcome authority. Only a separately installed application outcome policy SHALL promote validated business results; skeleton and verification-fixture output SHALL never establish clearance.

#### Scenario: Two invoices share a quantity finding
- **WHEN** per-case deliveries carry a shared PO-line finding from the same frozen analysis
- **THEN** import retains one consistent finding and its participants without duplicating exposure or accepting conflicting shared content

#### Scenario: Business policy is not installed
- **WHEN** a valid supported result is stored before the 050 outcome integration is available
- **THEN** execution completion and stored result are inspectable while business outcome and accepted-analysis authority remain unchanged

### Requirement: Scoped owner execution inspection
Authorized application readers SHALL obtain durable pending, running, failed and completed request state with bounded aggregate counts, safe errors and import disposition. The batch workspace SHALL refresh actual server state, retain batch-to-case navigation and distinguish execution completion from accepted business outcomes. Inspection SHALL expose no raw frozen payload, service secrets or private paths.

#### Scenario: Refresh or close browser during execution
- **WHEN** an owner closes the browser and later returns to the batch
- **THEN** execution continued independently and the workspace displays recovered server state rather than fixed queued or simulated completed feedback

#### Scenario: Mixed batch progress and foreign access
- **WHEN** a submission contains pending, completed and failed requests or a foreign reader requests it
- **THEN** authorized inspection shows accurate bounded counts and per-request state, while foreign access discloses no submission metadata

### Requirement: Immutable source hydration authority
Dispatch SHALL hydrate missing evidence only from snapshot-pinned immutable source and correction versions, with current admission/security authority and hash-verified original bytes. It SHALL freeze the complete bundle before submission, reuse it on retry, and recheck evidence authority before sending. Mutable current business values SHALL NOT replace frozen inputs.

#### Scenario: Evidence or lineage is unavailable
- **WHEN** a pinned source version is missing, lineage is ambiguous, bytes fail the frozen hash, or security authority is revoked
- **THEN** dispatch fails closed without manufacturing source data, weakening replay validation or sending unverified evidence
