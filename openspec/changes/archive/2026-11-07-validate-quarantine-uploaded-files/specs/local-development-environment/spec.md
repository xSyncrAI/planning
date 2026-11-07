# Local development environment delta

## MODIFIED Requirements

### Requirement: Deferred background processing
The default environment SHALL run automatic evidence validation for admitted uploads. Application analysis sync-worker activation SHALL remain story 039 and durable workflow-worker activation SHALL remain story 045. No sleeping placeholder or restarting one-shot diagnostic SHALL be presented as a working background consumer.

#### Scenario: Inspect initial process topology
- **WHEN** the developer inspects the default environment and its guide
- **THEN** it runs the synchronous diagnostic and automatic evidence validator, and explains where later analysis worker processes will attach

### Requirement: Synchronous diagnostic compatibility
The environment SHALL preserve the current browser-to-application-to-workflow synchronous diagnostic and its correlated errors. Evidence validation SHALL NOT imply durable analysis processing or business reconciliation. The existing host launcher and independent database-free service startup SHALL remain supported.

#### Scenario: Browser diagnostic succeeds
- **WHEN** the developer submits a message through Overview in the Compose environment
- **THEN** the UI receives the real normalized diagnostic result with the submitted request UUID and ordered graph steps

#### Scenario: Workflow dependency stops
- **WHEN** the workflow API is stopped and the developer submits a diagnostic
- **THEN** the UI displays a correlated failure with no fabricated success while the application liveness route remains available

## ADDED Requirements

### Requirement: Automatic validation lifecycle
Configured Linux/Compose local and demo intake environments SHALL automatically start and stop their evidence validator and scanning dependency. Database-free diagnostic startup SHALL remain independent. Readiness SHALL distinguish validator and scanner availability from API liveness. Demo reset SHALL fence and quiesce validator readers before removing evidence.

#### Scenario: Ordinary admitted upload
- **WHEN** a configured local environment admits synthetic files
- **THEN** persisted validation progresses automatically without an operator validation command and resumes pending work after restart

#### Scenario: Scanner outage
- **WHEN** scanning becomes unavailable
- **THEN** dependency readiness reports failure while API liveness and diagnostics remain available, and files remain gated until a successful retry

#### Scenario: Demo shutdown and reset
- **WHEN** demo tooling stops or resets its own environment
- **THEN** its validator is stopped or fenced before attributable file removal and unrelated resources are preserved

### Requirement: Explicit validation platform
Automatic validation SHALL run on Linux/Compose with enforced parser isolation and resource limits. Native host diagnostics and staging SHALL remain supported with validation disabled; enabling validation on an unsupported platform SHALL fail configuration without relaxing protections.

#### Scenario: Native macOS startup
- **WHEN** a developer starts the native host application without validation enabled
- **THEN** diagnostics and staging remain available and files remain unvalidated until handled by a supported environment

#### Scenario: Unsupported validation platform
- **WHEN** validation is explicitly enabled on a platform without the required isolation
- **THEN** configuration fails with actionable Linux/Compose guidance rather than starting a weaker parser
