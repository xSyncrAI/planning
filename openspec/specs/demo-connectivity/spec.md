# demo-connectivity Specification

## Purpose

Let developers verify a real browser-to-application-to-workflow HTTP round trip with a correlated diagnostic result, without implying business reconciliation or persistent processing.

## Requirements

### Requirement: Validated application diagnostic input
POST `/api/v1/demo-runs` SHALL require `schema_version: "1.0"`, a UUID `request_id`, and a strict string `message` of 1–1000 characters with non-whitespace content. Missing or unknown fields, unsupported versions, and invalid values SHALL return 422 before a workflow call.

#### Scenario: Reject invalid input without dispatch
- **WHEN** a request has a missing field, unknown field, unsupported version, malformed UUID, non-string message, blank message, or message over the length limit
- **THEN** the application returns 422 and makes no workflow request

### Requirement: Real correlated workflow round trip
A valid diagnostic request SHALL cause one HTTP POST to the configured workflow service's `/internal/v1/demo-runs`, preserving the validated request ID and message. HTTP 200 SHALL be returned only after the result satisfies the existing workflow demo contract, matches the request UUID, and contains the expected normalized message. No mock success or automatic retry SHALL replace a failed call.

#### Scenario: Successful diagnostic execution
- **WHEN** the workflow returns a valid result for `  Hello   xSyncrAI  ` with the matching request ID
- **THEN** the application returns the validated result with `Hello xSyncrAI`, `demo: true`, `status: "completed"`, and the ordered executed steps

#### Scenario: Reject incompatible or unrelated result
- **WHEN** an upstream 200 contains malformed JSON, invalid contract values, an unexpected normalized message, or a different request UUID
- **THEN** the application returns 502 with `workflow_invalid_response` and the original request ID, without a completed result

### Requirement: Bounded diagnostic failures
The application SHALL bound workflow calls with a finite timeout and return generic correlated errors: 503 `workflow_unavailable` for connection failure, 504 `workflow_timeout` for timeout, and 502 `workflow_failed` for non-200 workflow responses. These errors SHALL NOT expose upstream bodies, submitted messages, stack traces, or internal service addresses.

#### Scenario: Connection failure
- **WHEN** the workflow service cannot be reached
- **THEN** the application returns the defined 503 error with the submitted request ID

#### Scenario: Timeout
- **WHEN** the workflow call times out
- **THEN** the application returns the defined 504 error with the submitted request ID

#### Scenario: Upstream failure
- **WHEN** the workflow responds with a non-200 status
- **THEN** the application returns the defined 502 workflow failure without relaying the upstream body

### Requirement: Independent startup and configurable workflow target
The application SHALL support a configured workflow HTTP base URL and finite positive timeout, using loopback port 8001 and five seconds by default. Invalid configured values SHALL prevent startup; an unavailable workflow SHALL NOT prevent valid application startup or change the existing liveness responses.

#### Scenario: Start without the workflow
- **WHEN** the application starts with valid defaults and the workflow is stopped
- **THEN** existing health and discovery endpoints remain available, and only a diagnostic request reports workflow unavailability

#### Scenario: Configure a different local target
- **WHEN** the documented workflow target is changed to a local service on port 8002
- **THEN** diagnostic requests reach that target without source changes

#### Scenario: Reject invalid integration settings
- **WHEN** configuration contains a non-HTTP(S) target, target credentials/query/fragment, or a non-finite or non-positive timeout
- **THEN** application startup fails configuration validation

### Requirement: Truthful diagnostic browser interaction
Public `/diagnostics` and authenticated Overview SHALL offer a labeled Development connectivity panel with message input and Run demo action. It SHALL send a new UUID per submission through the application API only, show loading, prevent duplicate submissions while pending, and display validated result fields or an accessible error. It SHALL clear previous success on a new attempt and never claim business processing or persistent history.

#### Scenario: Display actual success
- **WHEN** a valid diagnostic response matches the current submission
- **THEN** the panel displays its request ID, normalized message, workflow version, and ordered steps as a diagnostic result

#### Scenario: Display failure and allow retry
- **WHEN** a call fails, times out, or returns an invalid or mismatched response
- **THEN** no previous success remains presented as current, an accessible error is shown, and the user can explicitly retry

#### Scenario: Do not call services on page load
- **WHEN** a user opens `/diagnostics` with no services running
- **THEN** the public diagnostic view remains usable without authentication or an automatic diagnostic request; private navigation still requires owner validation

### Requirement: Reproducible local connectivity verification
The project SHALL document separate startup commands and the request path for frontend development and built preview through the application API. Focused checks SHALL cover validation, dispatch/correlation, error handling, browser states, and session-gated navigation with a public diagnostic entry. Completion evidence SHALL include a real browser-triggered three-service success and visible dependency failure.

#### Scenario: Follow local setup
- **WHEN** a teammate follows the three-terminal setup with current locked dependencies and no database or model credentials
- **THEN** opening `/diagnostics` and submitting the sample message in development and built preview reaches the real graph and displays the correlated result

#### Scenario: Stop a dependency
- **WHEN** the workflow is stopped and the user submits another message
- **THEN** the panel shows a failure rather than successful processing, while public diagnostics remains usable and private routes retain session guards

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
