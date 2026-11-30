# Spec Delta

## ADDED Requirements

### Requirement: Submission-scoped accepted-run outcome summary
Authorized readers SHALL obtain a bounded versioned summary of accepted result categories pinned to organization, batch and submission. Categories SHALL derive from persisted application acceptance, identify their run basis and observation time, and distinguish unavailable coverage from zero. Current batch or human-review totals SHALL not substitute for accepted-run results. Never-accepted historical or invalid results SHALL not establish clearance.

#### Scenario: Two submissions share a batch
- **WHEN** an authorized reader requests the outcome summary for one submission
- **THEN** only its accepted results contribute, and a later submission's results or current queue totals do not replace its recorded run categories

#### Scenario: Accepted review outcome
- **WHEN** an accepted result requires review rather than auto-clearance
- **THEN** it contributes to the review-required accepted-run category and remains successful processing without payment authority

#### Scenario: Historical or unsupported result
- **WHEN** a submission includes never-accepted historical or invalid results, or accepted results lacking provable category coverage
- **THEN** those dispositions or coverage gaps remain explicit and no accepted clearance category is inferred

#### Scenario: Foreign reader or summary outage
- **WHEN** a foreign or revoked reader requests the summary, or its backing read fails
- **THEN** authorization denies metadata disclosure or availability fails explicitly without fabricating an empty successful summary

#### Scenario: Human-resolved acceptance
- **WHEN** the immutable acceptance record reports human_resolved
- **THEN** the summary reports Human-resolved separately from Auto-cleared and Review required, without treating human resolution as deterministic clearance

#### Scenario: Accepted run is subsequently superseded
- **WHEN** an accepted request later becomes non-active because of another run
- **THEN** its original recorded acceptance category remains in its submission summary and superseded status remains a separate current-state attribute

### Requirement: Blocked stage participants remain distinguishable
Stage inspection SHALL distinguish participants blocked by an earlier failure from participants queued to run. Mixed stages SHALL retain active, queued, completed, failed and blocked counts with explicit cohort accounting. Earlier-stage completion SHALL not be erased by a later failure. Released progress consumers SHALL remain compatible through a separately versioned blocked-aware read.

#### Scenario: Extraction failure blocks matching
- **WHEN** an extraction failure prevents a request from reaching matching
- **THEN** matching reports that participant blocked rather than queued and does not imply it will start automatically

#### Scenario: Mixed blocked and active participants
- **WHEN** one request is blocked while another is running and a third remains legitimately queued
- **THEN** all three states remain separately counted without double-counting or marking the whole stage blocked

### Requirement: Independent execution and stage observation availability
Progress inspection SHALL preserve readable recorded execution totals when detailed stage observations are unavailable. Execution read availability, worker-stage availability and time of actual advancement SHALL remain distinguishable. Successful inspection SHALL not imply fresh worker advancement. Existing versioned progress and execution consumers SHALL remain compatible; observation fixes SHALL retain fencing and revision-order guarantees.

#### Scenario: Running request has no stage payload
- **WHEN** execution totals can be read but a running request lacks detailed telemetry
- **THEN** readable recorded execution totals remain available with explicit stage-detail unavailability and no invented stage advancement

#### Scenario: Database observation succeeds while worker updates fail
- **WHEN** the application reads retained request states successfully but workflow sync is unavailable
- **THEN** inspection distinguishes those recorded totals from live worker observation and preserves last actual advancement separately

#### Scenario: Reordered telemetry and restored observation
- **WHEN** a stale stage frame arrives after a newer one or observation resumes after an outage
- **THEN** stale data cannot regress the run, and recovery observes the same submission without restarting execution

### Requirement: Bounded selected-submission request activity
Authorized request activity SHALL remain pinned to the selected submission and use bounded pagination with safe request/run identity, observed stage state and available reasons. Missing observations SHALL be explicit. Activity inspection SHALL not require loading all result or evidence content and SHALL not create processing commands or infer a chronological event history from aggregate snapshots.

#### Scenario: Reader expands activity on a large batch
- **WHEN** a reader expands activity or requests the next page for a thousand-request submission
- **THEN** a bounded page is returned without fetching all request observations or evidence content

#### Scenario: Submission or organization changes during a read
- **WHEN** scope changes while an earlier activity request is in flight
- **THEN** the old response cannot populate the newly selected scope and foreign request metadata remains unavailable
