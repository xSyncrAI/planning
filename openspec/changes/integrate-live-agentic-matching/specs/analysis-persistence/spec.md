# Spec Delta

## ADDED Requirements

### Requirement: Frozen matching execution configuration
Live matching mode, model, prompt/tool/schema identities and finite limits SHALL be pinned to the immutable request configuration before dispatch. Retry SHALL reuse that configuration. New versioned integrated contracts SHALL explicitly support investigation records while existing published contracts and historical result bytes remain readable and unchanged.

#### Scenario: Configuration changes after dispatch
- **WHEN** an operator changes live mode or model while a job is pending
- **THEN** the existing request retains its frozen configuration and cannot be silently upgraded or downgraded

#### Scenario: Historical deterministic result
- **WHEN** an existing deterministic envelope or stored result is inspected or replayed
- **THEN** its original decoder and authority rules apply without a version rewrite

### Requirement: Durable live matching reservations
Before a provider dispatch, live matching SHALL atomically reserve a call and conservative maximum cost under finite logical-investigation, batch and authorized-run limits. Reservations SHALL survive retries, duplicate deliveries and lease replacement. Unknown usage or interrupted dispatch SHALL retain its reservation. Model selection and explicit spend/request/retry authorization SHALL precede paid testing.

#### Scenario: Crash after dispatch
- **WHEN** a worker loses its lease after reserving a call without recording a response
- **THEN** recovery retains the charged reservation and cannot blindly repeat that dispatch or exceed shared limits

#### Scenario: Concurrent registry executions
- **WHEN** separate target jobs investigate the same case in the same frozen snapshot and configuration
- **THEN** they reuse one fenced logical investigation and recorded output rather than independently spending for that case

#### Scenario: Budget unavailable
- **WHEN** a call lacks sufficient reservation capacity or a configured price ceiling
- **THEN** it does not start and the investigation reports an explicit unavailable or budget state

### Requirement: Immutable investigation records and offline replay
Investigation records SHALL preserve request/input/context identities, sanitized provider and requested/returned model metadata, versions, attempts, available usage, tool audit, validated conclusions and failure state. Replay SHALL validate recorded tool inputs/results, exact citations and conclusions against frozen evidence without provider calls. Audit SHALL exclude credentials and private reasoning.

#### Scenario: Supervisor or downstream replay
- **WHEN** a supervisor, reconciliation stage or importer validates recorded live output
- **THEN** verification makes zero provider calls and rejects changed tool evidence or unsupported citations

#### Scenario: Ambiguous provider completion
- **WHEN** a dispatch may have completed but no usable response was durably recorded
- **THEN** recovery records an indeterminate failure rather than inventing successful live participation

### Requirement: Guarded advisory recommendation import
Application import SHALL independently validate investigation versions, tenant/case/request/input/context binding, candidate membership, citation support and state consistency. Recommendations SHALL persist separately from confirmed links and outcome checks with idempotent identity. Existing freshness, security, correction, policy and promotion fences SHALL remain authoritative.

#### Scenario: Repeated import
- **WHEN** identical output is delivered after a lost response
- **THEN** recommendation and history effects occur once; conflicting output is rejected

#### Scenario: Forged or stale recommendation
- **WHEN** a result cites foreign evidence, changes candidate scope or races a correction
- **THEN** it cannot replace current accepted analysis or establish confirmation/clearance; valid obsolete output remains historical

### Requirement: Matching failure does not seek a preferred outcome
Refusal, malformed output, provider outage or exhausted matching limits SHALL retain unresolved deterministic results and actual failure state when valid final output fits the enclosing deadline. Such completed fallback results SHALL NOT trigger durable retries to seek a match. Deadline expiry before final validation SHALL remain processing failure.

#### Scenario: Outage with time remaining
- **WHEN** permitted transient matching attempts fail while deterministic analysis remains valid
- **THEN** execution can complete with review blockers and explicit provider failure rather than successful live investigation

#### Scenario: Lease expires during a call
- **WHEN** the current executor loses its lease
- **THEN** it cannot commit authoritative investigation completion, result or promotion effects and its outstanding reservation remains accounted for
