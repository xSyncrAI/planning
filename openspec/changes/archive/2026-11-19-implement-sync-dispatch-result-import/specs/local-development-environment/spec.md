# Spec Delta

## MODIFIED Requirements

### Requirement: Deferred background processing
The default environment SHALL run automatic evidence validation and normalization. Configured application analysis sync SHALL run a real recoverable process for story 039; durable workflow execution remains owned by 045 and business pipeline integration by 050. No sleeping placeholder or restarting one-shot diagnostic SHALL be presented as a working background consumer.

#### Scenario: Inspect initial process topology
- **WHEN** the developer inspects the configured environment and its guide
- **THEN** it identifies the synchronous diagnostic, evidence validator, normalizer, application sync process and durable workflow worker, including the separate business pipeline integration boundary

## ADDED Requirements

### Requirement: Private application sync lifecycle
Configured local and demo environments SHALL run application sync with only its restricted sync database capability, internal workflow credential and private read-only evidence access. Startup SHALL NOT migrate or provision business policy. Disabled database-free diagnostics SHALL need neither capability. Shutdown and owned demo reset SHALL quiesce sync before replacing its target state.

#### Scenario: Inspect mounts and restart
- **WHEN** configured sync is inspected and restarted
- **THEN** it has no migration/admin credential, browser-exposed secret or direct workflow database capability, and pending deliveries resume without losing records

#### Scenario: Reset races outstanding HTTP
- **WHEN** an owned demo reset begins while sync is polling or submitting
- **THEN** old sync work is fenced and stopped before reset, and cannot import into a replacement environment or affect neighboring resources

### Requirement: Truthful sync readiness and compatibility
Readiness SHALL distinguish sync liveness, compatible application schema, workflow transport availability and actual business runner capability. Unsupported business transport SHALL produce explicit unavailable feedback without claiming reconciliation readiness. Existing synchronous diagnostics and durable skeleton behavior SHALL remain compatible.

#### Scenario: Only the skeleton runner is available
- **WHEN** sync can reach the workflow but its business runner is not installed
- **THEN** readiness identifies the unsupported capability and owner status claims no business completion, while diagnostics and supported skeleton calls remain usable

#### Scenario: Workflow or sync outage
- **WHEN** the sync process stops or workflow becomes unreachable
- **THEN** dependency checks report the affected component, API liveness remains separately observable, and durable work recovers after restoration
