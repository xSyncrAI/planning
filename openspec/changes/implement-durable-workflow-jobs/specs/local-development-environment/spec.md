# Spec Delta

## MODIFIED Requirements

### Requirement: Deferred background processing
The default environment SHALL run automatic evidence validation for admitted uploads and automatic normalization after successful validation. Configured durable workflow processing SHALL run one separate queue consumer under story 045. Application analysis sync-worker activation SHALL remain story 039. No sleeping placeholder or restarting one-shot diagnostic SHALL be presented as a working background consumer.

#### Scenario: Inspect initial process topology
- **WHEN** the developer inspects the configured environment and its guide
- **THEN** it runs the synchronous diagnostic, automatic evidence validator, automatic normalizer and one durable workflow consumer, and identifies application analysis dispatch/import as deferred

## ADDED Requirements

### Requirement: Durable workflow environment lifecycle
Configured Compose startup SHALL wire private workflow runtime credentials and service authentication into the durable API and separate consumer. Long-running containers SHALL receive no migration or administrative credentials or evidence mounts. Native database-free diagnostics SHALL remain supported with durable processing disabled. Startup SHALL NOT migrate schemas implicitly.

#### Scenario: Configured start and restart
- **WHEN** an explicitly initialized configured environment starts or restarts
- **THEN** one real queue consumer resumes eligible persisted work and the durable API uses runtime-only credentials

#### Scenario: Independent diagnostic startup
- **WHEN** the workflow service starts without durable settings or PostgreSQL
- **THEN** existing diagnostic routes and one-shot commands work and durable endpoints do not claim availability

### Requirement: Workflow dependency readiness and shutdown
Readiness SHALL distinguish durable API database/schema capability and worker heartbeat from process liveness. Shutdown SHALL stop new claims and terminate or reap owned execution before exit. Reset tooling SHALL quiesce workflow consumers before replacing its database; ordinary stop SHALL retain jobs and results.

#### Scenario: Database or worker outage
- **WHEN** durable storage is unavailable or the consumer heartbeat becomes stale
- **THEN** dependency readiness reports the specific unavailable capability without making the database-free diagnostic liveness fail

#### Scenario: Restart and attributable cleanup
- **WHEN** a worker stops during a claimed execution or isolated verification cleans up
- **THEN** persisted unfinished work remains recoverable under lease fencing and cleanup affects only harness-owned resources
