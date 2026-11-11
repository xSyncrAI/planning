# Spec Delta

## MODIFIED Requirements

### Requirement: Deferred background processing
The default environment SHALL run automatic evidence validation for admitted uploads and automatic normalization after successful validation. Application analysis sync-worker activation SHALL remain story 039 and durable workflow-worker activation SHALL remain story 045. No sleeping placeholder or restarting one-shot diagnostic SHALL be presented as a working background consumer.

#### Scenario: Inspect initial process topology
- **WHEN** the developer inspects the default environment and its guide
- **THEN** it runs the synchronous diagnostic, automatic evidence validator and automatic normalizer, and explains where later analysis worker processes will attach

## ADDED Requirements

### Requirement: Automatic normalization lifecycle
Supported Linux/Compose local and demo environments SHALL start and stop automatic normalization with the application. Readiness SHALL distinguish normalization capability failures from liveness. Native database-free diagnostics SHALL remain available without normalization; explicit enablement on unsupported hosts SHALL fail configuration. Startup SHALL NOT migrate or delete evidence.

#### Scenario: Native diagnostics
- **WHEN** a developer starts the database-free diagnostic on macOS with normalization disabled
- **THEN** the synchronous diagnostic remains usable without claiming normalization readiness

#### Scenario: Normalization isolation unavailable
- **WHEN** configured normalization cannot establish its bounded isolated execution
- **THEN** its readiness fails safely without consuming evidence through an unbounded fallback

### Requirement: Normalizer reset and shutdown containment
Shutdown and demo reset SHALL stop new normalization claims and wait for or terminate and reap owned interpretation work before private evidence removal. Database and filesystem fences SHALL prevent obsolete publication. Verification SHALL exercise these races only on harness-owned disposable resources and preserve neighboring resources.

#### Scenario: Reset races interpretation
- **WHEN** demo reset starts while a normalizer holds an evidence reader
- **THEN** reset fences publication and quiesces that reader before removing its attributable files

#### Scenario: Ordinary restart
- **WHEN** the API restarts without deleting volumes
- **THEN** completed normalization persists and expired unfinished work is recoverable without duplicate source records
