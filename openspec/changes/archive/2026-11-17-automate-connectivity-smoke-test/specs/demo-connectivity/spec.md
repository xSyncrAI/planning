# Spec Delta

## ADDED Requirements

### Requirement: One-command browser smoke acceptance
The project SHALL provide one documented local command that executes the real React diagnostic through the application API and workflow service, checks database and migration readiness separately, and exits zero only when all required assertions and cleanup succeed. It SHALL require no model credentials or owner account.

#### Scenario: Real successful browser submission
- **WHEN** the command opens public `/diagnostics` and submits `  Hello   xSyncrAI  ` using the UI
- **THEN** the browser sends a new UUID through the same-origin application route and displays the matching request ID, `Hello xSyncrAI`, `demo-v1`, and ordered `normalize_message`, `build_result` steps
- **AND** the actual response has schema version `1.0`, completed status and `demo: true`, without fabricated or intercepted success responses

### Requirement: Smoke database and migration gates
Smoke acceptance SHALL explicitly initialize only its disposable database, assert that application, workflow and evaluation migration revision sets equal their checkout heads, and verify restricted runtime database access. A running process, open port, or printed revision alone SHALL NOT satisfy these gates.

#### Scenario: Fresh and repeated initialization
- **WHEN** smoke acceptance initializes a fresh owned database and repeats initialization
- **THEN** all three histories match expected heads and restricted application/workflow queries succeed with cross-schema access denied

#### Scenario: Detect missing migration state
- **WHEN** an owned history is below its expected head
- **THEN** the migration assertion fails before repair rather than treating successful connectivity as migration readiness
- **AND** explicit upgrade restores the expected state and the assertion subsequently passes

### Requirement: Smoke dependency outage and recovery evidence
Smoke acceptance SHALL exercise actual workflow, application and database outages on its owned environment. It SHALL distinguish expected failures from unexpected command failures, verify recovery, and report database readiness independently from process liveness and database-free diagnostic success.

#### Scenario: Workflow outage after success
- **WHEN** the workflow is stopped after a successful browser diagnostic and the user submits again
- **THEN** the API returns correlated 503 `workflow_unavailable`, the browser shows an accessible error and removes prior success, and API liveness remains available
- **AND** restoring the workflow permits a fresh successful submission

#### Scenario: Application outage after success
- **WHEN** the application is stopped and the browser submits again
- **THEN** the browser shows an accessible failure, removes prior success and permits retry
- **AND** restoring the application permits a fresh successful submission

#### Scenario: Database outage
- **WHEN** PostgreSQL is stopped while application and workflow remain running
- **THEN** restricted database readiness fails within a finite deadline while application liveness and a fresh browser diagnostic succeed
- **AND** restoring PostgreSQL restores readiness and migration-head assertions

### Requirement: Bounded isolated smoke lifecycle
Smoke acceptance SHALL create unique disposable resources and loopback ports, refuse adoption of existing developer/demo targets, bound subprocesses and readiness checks, and clean up only its owned resources after success, failure or interruption. Output SHALL identify stages without revealing private credentials. Missing prerequisites or cleanup failure SHALL produce nonzero exit.

#### Scenario: Missing browser prerequisite
- **WHEN** the pinned browser or another required local tool is unavailable
- **THEN** the command exits nonzero with an actionable prerequisite message and does not silently install software or skip browser assertions

#### Scenario: Failure or interruption cleanup
- **WHEN** startup, an assertion or interruption ends the run
- **THEN** owned containers, volumes and processes are removed within bounded cleanup, unrelated resources are preserved, and any cleanup failure is reported as failure
