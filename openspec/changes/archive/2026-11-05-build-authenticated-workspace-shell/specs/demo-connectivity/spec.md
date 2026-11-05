# Spec Delta

## MODIFIED Requirements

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
