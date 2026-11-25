# Spec Delta

## ADDED Requirements

### Requirement: Discoverable case revisions
Authorized readers SHALL discover every retained case input revision through bounded deterministic pages. Each entry SHALL identify its immutable revision, recording time, known actor, current-input marker and scoped detail links. Known original and correction values and evidence membership SHALL remain accessible; unprovable historical membership SHALL remain explicitly unknown.

#### Scenario: Discover a revision without a correction receipt
- **WHEN** a reader lists a case with an initial revision and two correction revisions
- **THEN** all three revisions are discoverable and their detail links identify the correct immutable header, stable lines and evidence membership

#### Scenario: Historical values after later correction
- **WHEN** the current PO reference differs from an earlier revision
- **THEN** the earlier detail retains its exact prior value and provenance while current case reads continue to expose the effective current value

#### Scenario: Unknown legacy membership
- **WHEN** a retained revision has no provable complete historical evidence membership
- **THEN** inspection labels membership unknown rather than substituting the current link set or presenting a verified empty set

### Requirement: Discoverable logical analysis runs
Authorized readers SHALL discover retained analysis requests for a case as distinct logical runs, including pending, failed, superseded and historical requests. Entries SHALL expose request/submission identities, pinned input revision, shared context and policy versions, safe processing/import state and separate active-request and accepted-result markers. Worker retries SHALL NOT become additional logical runs.

#### Scenario: Unchanged rerun and retry
- **WHEN** an owner submits an unchanged new-key rerun and its worker retries automatically
- **THEN** history has one new logical run with the retained input revision and a new request identity, while automatic retries retain that identity

#### Scenario: Old pending run is superseded
- **WHEN** a new authorized request supersedes an earlier pending request
- **THEN** both remain discoverable and only the new request is active, independently of which result remains accepted

#### Scenario: Failed rerun after clearance
- **WHEN** an unchanged rerun fails after an earlier accepted clearance
- **THEN** history reports its processing failure separately and the earlier current accepted outcome remains unchanged

### Requirement: Run-bound historical findings
Historical run reads SHALL bind values, checks, shared participants, explanations, citations and version metadata to the selected immutable request/result. They SHALL distinguish frozen inputs from effective values adopted by that run, including PDF interpretation and owner corrections. Missing, unsupported or invalid historical projections SHALL report availability explicitly without substituting current findings or fabricating completion.

#### Scenario: Earlier result inspected after new acceptance
- **WHEN** a reader opens an earlier run after corrected evidence produces a new accepted result
- **THEN** the earlier run exposes its own comparisons, explanation and provenance with historical labeling, without returning the newer result's content

#### Scenario: Pending or failed first run
- **WHEN** the selected request has no valid stored result
- **THEN** inspection exposes its actual execution state and explicit findings unavailability without successful checks, invented values or clearance

#### Scenario: PDF interpretation differs from input revision
- **WHEN** a run adopted PDF extraction while its immutable submitted revision had unknown business fields
- **THEN** inspection distinguishes the submitted unknowns, run-specific extracted values and owner corrections without reading a later interpretation as that run's input

#### Scenario: Shared finding inspection
- **WHEN** an earlier run contains a shared quantity finding
- **THEN** the finding retains its own frozen context and attributable participants without mixing later case revisions or counting shared exposure as independent losses

### Requirement: Inspectable decision applicability
History SHALL preserve immutable decision receipts and distinguish their committed effects, resolution applicability recorded at run acceptance, and applicability to the current accepted analysis. Changed or unprovable semantic evidence SHALL NOT inherit resolution authority. Legacy acceptance applicability without recorded proof SHALL remain unknown rather than being asserted as a historical fact.

#### Scenario: Unchanged semantic discrepancy
- **WHEN** a new accepted run has the same certain semantic evidence scope as a previously resolved issue
- **THEN** inspection identifies the applicable resolution and original receipt without implying that a new owner decision occurred

#### Scenario: Evidence or rule changes
- **WHEN** a new accepted run changes a resolved scope's compared values, source authority, participants or rule basis
- **THEN** the earlier decision remains inspectable and the affected current issue requires renewed review

#### Scenario: New decision after run acceptance
- **WHEN** an owner resolves an issue after a run was accepted
- **THEN** current applicability can reflect the new receipt while the recorded acceptance applicability for that run remains unchanged

#### Scenario: Legacy acceptance lacks proof
- **WHEN** an earlier accepted run predates durable applicability observations
- **THEN** inspection reports acceptance applicability as unknown and preserves any independently available decision receipt and semantic basis

### Requirement: Historical pagination and current authority
History endpoints SHALL use bounded deterministic pages and scope continuations/fragments to organization, case, collection and selected historical identity. Every read SHALL recheck current organization authority. Historical identifiers SHALL grant no source-content authority. Historical reads SHALL have no business writes or provider calls and SHALL exclude raw envelopes, private paths, credentials and evaluation labels.

#### Scenario: Cross-case or cross-run cursor
- **WHEN** a reader reuses a cursor or fragment identity for another organization, case, run or collection
- **THEN** it is rejected without disclosing foreign metadata or rebinding to the other resource

#### Scenario: Acceptance during pagination
- **WHEN** case acceptance advances while a reader traverses a selected historical run
- **THEN** continuation either retains that run's pinned content or reports an explicit version conflict, and never silently switches to the newer result

#### Scenario: Revocation after first page
- **WHEN** organization membership or source-content authority is revoked after a first history page
- **THEN** subsequent case reads reauthorize membership and source retrieval independently enforces current security and integrity gates

#### Scenario: Unavailable or oversized historical projection
- **WHEN** required history persistence is unavailable or a selected stored projection cannot be safely served within published limits
- **THEN** inspection returns safe unavailability rather than a misleading empty successful history or a partially truncated exact value

### Requirement: Existing correction and rerun lifecycle compatibility
History SHALL reflect existing owner corrections and explicit reruns without creating either during reads. Material field or eligible same-batch evidence-link changes SHALL retain new revisions and stale prior analysis until explicit rerun acceptance; no-ops SHALL retain revisions. Finalized batch membership SHALL remain closed and rejected cases SHALL remain closed to new corrections/reruns.

#### Scenario: Newly associated included receipt
- **WHEN** an owner materially links an eligible receipt already included in the finalized batch and explicitly reruns the case
- **THEN** history preserves old/new link membership, the new revision and request, prior decisions and any renewed-review requirement without changing original evidence

#### Scenario: Correction before rerun
- **WHEN** an owner saves a material correction without submitting a rerun
- **THEN** history exposes the new revision and stale accepted analysis but no new logical run or automatic clearance

#### Scenario: No-op and exact replay
- **WHEN** a correction is a semantic no-op or an authorized command is replayed exactly
- **THEN** discovery contains no duplicate revision, logical run or decision caused by that no-op or replay

#### Scenario: Later upload or rejected case
- **WHEN** a caller attempts a new upload into finalized membership or a new correction/rerun on a rejected case
- **THEN** the existing command refuses the operation and historical inspection does not reopen the batch or case
