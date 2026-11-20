## ADDED Requirements

### Requirement: Durable application business jobs
Authenticated business submission SHALL persist the exact supported application envelope and return recoverable job status. Equal request retries SHALL reuse one job; changed content or transport under the same request identity SHALL conflict. Business execution SHALL retain fenced leases, independent renewal, bounded retries and sanitized attempt observations without weakening skeleton isolation.

#### Scenario: Lost acceptance and restart
- **WHEN** a business submission commits but its response is lost and both services restart
- **THEN** application retry recovers the same job and frozen envelope and polling recovers its durable terminal state

#### Scenario: Expired executor returns
- **WHEN** a business executor returns after lease replacement or expiry, including expiry during a lock wait
- **THEN** it cannot commit observations, results or failures against the replacement attempt

#### Scenario: Successful review result
- **WHEN** execution completes with a valid review blocker or deterministic explanation fallback
- **THEN** the job completes without retrying to seek clearance; only transient processing failures receive at most three executions

### Requirement: Versioned integrated result transport
The integrated business contract SHALL identify its transport and mapping versions and retain complete checks, explanations, blockers, provenance and actual execution versions. Unsupported or legacy output SHALL NOT gain outcome authority through a version rewrite. Existing immutable envelopes, historical results and released diagnostic/skeleton contracts SHALL remain inspectable and unchanged.

#### Scenario: Rich result mapping
- **WHEN** a real business result is stored
- **THEN** its exact values, applicability, categories, shared participants, readable explanation references and version metadata remain available without reducing the explanation to identifier lists

#### Scenario: Legacy stored result
- **WHEN** a pre-integration stored result or skeleton/verification result is encountered
- **THEN** it remains historical or unpromoted and cannot be relabeled as an eligible integrated result

### Requirement: Complete clearance policy coverage
Application outcome policy SHALL independently derive required check coverage from the immutable supported policy and input structure. Auto-clearance SHALL require current validated evidence, confirmed required links, no unresolved required blockers, and every required check completed with pass. Missing, duplicate, unknown, failed, unevaluable or incomplete required observations SHALL NOT establish clearance. Model confidence and workflow eligibility flags SHALL grant no authority.

#### Scenario: Empty or partial all-pass result
- **WHEN** a result supplies no checks or omits a required line, invoice, duplicate or shared quantity check while all supplied checks pass
- **THEN** it is rejected as an invalid mapping and cannot become the accepted analysis or overwrite a previous accepted outcome

#### Scenario: Valid unresolved evidence
- **WHEN** complete validated output reports unresolved identity, missing required fields, unsupported units, duplicate candidates or unevaluable receipt coverage
- **THEN** the application accepts a current analysis as awaiting_review and retains its blockers and check categories

#### Scenario: Complete passing case
- **WHEN** current supported evidence and confirmed links satisfy the independently expected check inventory with every required check passing and no required blocker
- **THEN** the application accepts auto_cleared solely for reconciliation, with no payment authorization or execution

### Requirement: Recoverable guarded outcome promotion
Stored integrated results SHALL be promoted through recoverable bounded work. Promotion SHALL atomically recheck active request, case revision/version, shared context, selected immutable policy, current evidence authority and authoritative decisions. It SHALL commit accepted analysis, freshness, outcome, normalized checks/provenance and attributable history once. Valid obsolete results SHALL remain historical without changing current state.

#### Scenario: Result stored before promoter restart
- **WHEN** result storage succeeds and the process stops before promotion
- **THEN** restart resumes promotion without rerunning the workflow or duplicating accepted analysis, shared findings or history

#### Scenario: Correction, revocation or decision races promotion
- **WHEN** input/context, selected policy, evidence authority, active request or an authoritative decision changes before promotion commits
- **THEN** output cannot replace the current accepted analysis, clear stale state, close or reopen the case, and its obsolete disposition is retained

#### Scenario: Promotion response lost
- **WHEN** promotion commits and is repeated after a lost response
- **THEN** the same accepted result and outcome are returned without another case-version increment or history event

#### Scenario: Concurrent shared results
- **WHEN** separate requests carry a shared finding in the same snapshot and rule context
- **THEN** identical content is stored once and conflicting content is rejected without partial accepted state

#### Scenario: Failed unchanged rerun
- **WHEN** an unchanged rerun fails execution, mapping or promotion validation
- **THEN** its processing error remains visible while the previous accepted current result and outcome remain intact

### Requirement: Truthful accepted outcome inspection
Authorized existing batch/case reads SHALL distinguish completed execution, pending promotion, accepted current analysis, stale or historical output and processing failure. Accepted checks and grounded explanations SHALL resolve to retained source/correction provenance. Foreign readers SHALL receive no analysis metadata, raw envelopes, private paths or service credentials.

#### Scenario: Browser returns after completion
- **WHEN** an owner returns after closing the browser during processing
- **THEN** persisted execution and case reads show actual accepted auto-clearance or review-required outcomes, rather than a simulated completion or automatic payment approval

#### Scenario: Completed execution is not yet accepted
- **WHEN** the workflow completes but result validation or promotion has not succeeded
- **THEN** inspection identifies outcome-pending or failed import state without presenting an accepted reconciliation outcome

### Requirement: Frozen rejection authority
New application snapshots SHALL freeze a rejected registry member's persisted decision identity, actor, authority reference, recorded time and rationale under its organization/case authority. Existing snapshots SHALL remain immutable. Publication or mapping SHALL fail closed when a rejected member lacks attributable frozen authority; dispatch SHALL NOT substitute a later decision.

#### Scenario: Rejected demand in a fresh snapshot
- **WHEN** a fresh analysis snapshot contains a rejected invoice with a persisted rejection decision
- **THEN** it freezes that rejection authority so reconciliation excludes its demand while retaining it in duplicate detection

#### Scenario: Unattributable rejection
- **WHEN** a rejected registry member has no consistent rejection decision or a historical snapshot has only a rejection timestamp
- **THEN** fresh publication or legacy mapping fails explicitly without manufacturing authority, and retained snapshot bytes remain unchanged
