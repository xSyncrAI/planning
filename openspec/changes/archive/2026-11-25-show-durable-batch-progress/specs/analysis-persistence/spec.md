# Spec Delta

## ADDED Requirements

### Requirement: Versioned scoped stage inspection
Authorized readers SHALL obtain versioned progress pinned to organization, batch, submission and request/run identities. Inspection SHALL expose bounded stage counts, safe reasons, observation revision and timestamps without raw evidence, provider responses or private paths. Existing execution inspection SHALL remain compatible.

#### Scenario: Recover and inspect a submission
- **WHEN** a reader returns after browser or service restart
- **THEN** persisted identities recover the same submission's progress and distinguish it from later case reruns

#### Scenario: Foreign or revoked reader
- **WHEN** a foreign reader or reader whose membership was revoked requests progress or discovery
- **THEN** current authorization denies access without disclosing batch or run metadata

### Requirement: Fenced ordered stage observations
Stage observations SHALL derive from actual lifecycle events, carry attempt generation and ordering, and persist under current lease authority. Repeated or older observations SHALL NOT double-count work or overwrite newer state. Progress SHALL remain observational and SHALL NOT alter immutable analysis inputs, result acceptance or business authority.

#### Scenario: Old executor resumes
- **WHEN** an expired worker publishes a stage after a replacement attempt owns the job
- **THEN** its write is rejected and the replacement progress remains authoritative

#### Scenario: Duplicate or out-of-order projection
- **WHEN** sync receives a repeated or older observation
- **THEN** stored progress does not regress or accumulate duplicate completed units

### Requirement: Honest lifecycle stage mapping
Progress SHALL represent validation/readiness, extraction, matching, reconciliation and outcome preparation from actual intake, execution and import events. Work completed before analysis SHALL remain distinguishable from current activity. Unobserved or unsupported stages SHALL remain explicitly unavailable; execution completion SHALL NOT imply accepted outcomes or payment authority.

#### Scenario: Intake already prepared
- **WHEN** analysis starts using finalized prepared evidence
- **THEN** progress reports prior validation/readiness accurately without pretending that validation restarted

#### Scenario: Completed workflow awaiting import
- **WHEN** workflow execution completes but application result disposition is pending
- **THEN** outcome preparation remains unfinished and no accepted-result total is fabricated

#### Scenario: Historical or invalid result
- **WHEN** import records a historical or invalid disposition
- **THEN** progress distinguishes that disposition from a current accepted result and retains failure or supersession information

### Requirement: Explicit progress cohorts and concurrency
Every count SHALL identify its unit and cohort. Unique files SHALL be counted by scoped occurrence identity, separately from case/request executions and repeated frozen-registry work. Concurrent stages SHALL remain visible. Unknown denominators SHALL remain unavailable; excluded or failed files SHALL NOT be counted as successful. No percentage or ETA SHALL be invented.

#### Scenario: Shared registry evaluated repeatedly
- **WHEN** multiple case requests each process the same frozen registry
- **THEN** request work is counted separately and unique file totals do not multiply by request count

#### Scenario: Concurrent stages with failures
- **WHEN** files or requests occupy extraction and matching while another fails
- **THEN** inspection retains both active-stage counts and the failed cohort without claiming all files passed

### Requirement: Progress freshness and recovery
Inspection SHALL distinguish queued, running, completed, partial-failure and failed processing from stalled or unavailable observation. Last actual progress SHALL be distinct from last successful observation. Polling SHALL be bounded, recover after disconnect and preserve last-known state with explicit freshness; heartbeat alone SHALL NOT prove stage advancement.

#### Scenario: Heartbeat without advancement
- **WHEN** a worker remains alive but no new work progress occurs beyond the declared freshness threshold
- **THEN** inspection reports stalled progress without inventing advancement or terminal failure

#### Scenario: Observation outage and recovery
- **WHEN** status becomes unavailable and later reconnects
- **THEN** last-known progress is labeled stale or unavailable and recovery resumes the same durable run without resubmission

#### Scenario: Legacy job lacks stage telemetry
- **WHEN** an existing job supplies only broad execution state
- **THEN** accurate execution totals remain available while unsupported stage detail is explicitly unavailable
