# local-development-environment Specification

## Purpose

Provide a reproducible local xSyncrAI environment with persistent dependencies, controlled access, and verifiable synchronous diagnostic connectivity before background processing is implemented.

## Requirements

### Requirement: Reproducible environment startup
The project SHALL provide documented Docker Compose build and startup commands for the UI, application API, workflow API, PostgreSQL, Mailpit, and scanning dependency using the checkout's locked application dependencies. Setup SHALL require no host Node or Python installation for the Compose path.

#### Scenario: Fresh developer setup
- **WHEN** a developer with the documented Docker/Compose prerequisites follows local configuration, build, initialization, and startup instructions
- **THEN** all six services become available with documented local URLs and dependency status
- **AND** no model credentials or external email account are required

### Requirement: Synchronous diagnostic compatibility
The environment SHALL preserve the current browser-to-application-to-workflow synchronous diagnostic and its correlated errors. Evidence validation SHALL NOT imply durable analysis processing or business reconciliation. The existing host launcher and independent database-free service startup SHALL remain supported.

#### Scenario: Browser diagnostic succeeds
- **WHEN** the developer submits a message through Overview in the Compose environment
- **THEN** the UI receives the real normalized diagnostic result with the submitted request UUID and ordered graph steps

#### Scenario: Workflow dependency stops
- **WHEN** the workflow API is stopped and the developer submits a diagnostic
- **THEN** the UI displays a correlated failure with no fabricated success while the application liveness route remains available

### Requirement: Controlled local exposure
All published ports SHALL bind to loopback. SMTP and scanner ports SHALL remain unpublished. The UI SHALL reach the application through its same-origin proxy; the workflow service SHALL be called by the application. Evidence and private configuration SHALL NOT be publicly served or exposed to the workflow container through shared mounts.

#### Scenario: Inspect network and mounts
- **WHEN** the effective Compose configuration and running containers are inspected
- **THEN** every published port binds to loopback and neither SMTP nor scanning is published
- **AND** frontend and workflow containers have no evidence or administrative credential mounts

### Requirement: Persistent local state
Database records, staged evidence, accepted evidence, and scanner signatures SHALL use persistent project-scoped volumes. Ordinary stop/start and container recreation SHALL preserve them. Verification SHALL operate on an isolated project and SHALL NOT adopt or reset existing developer resources.

#### Scenario: Restart with sentinel data
- **WHEN** verification writes synthetic database and file sentinels, recreates containers without removing volumes, and reads them back
- **THEN** the sentinels remain intact in their original locations

### Requirement: Explicit database administration
The environment SHALL expose explicit initialization and upgrade commands that reuse 006 tooling with an explicit target. Ordinary API startup SHALL NOT bootstrap or migrate schemas. Administrative and migration credentials SHALL be absent from long-running application containers; private generated credentials SHALL remain untracked and redacted from normal output.

#### Scenario: Initialize and repeat
- **WHEN** the developer explicitly initializes a fresh Compose database and repeats initialization with the same private profile
- **THEN** all three histories reach head without changing existing credentials or losing records
- **AND** subsequent ordinary startup performs no migration

### Requirement: Truthful dependency readiness
Environment verification SHALL separately report API liveness and database, mail, storage, and scanner readiness. A running process or open port alone SHALL NOT establish full dependency readiness. Missing scanner signatures, failed initialization, or dependency timeouts SHALL produce an actionable nonzero verification result.

#### Scenario: Scanner is not ready
- **WHEN** signatures cannot be loaded within the documented readiness timeout
- **THEN** verification fails with a scanner-specific explanation rather than reporting the environment ready

### Requirement: Local mail and scanning verification
The environment SHALL support a synthetic SMTP delivery check visible in Mailpit and a scanner check distinguishing a clean file from a standard harmless antivirus test fixture. These checks SHALL NOT implement account messages, upload authorization, or file-promotion policy.

#### Scenario: Verify dependency behavior
- **WHEN** isolated verification submits a message to a synthetic .test recipient and scans the two test files
- **THEN** the captured message can be inspected in Mailpit and the scanner reports the expected distinct results

### Requirement: Safe documented lifecycle
Documentation SHALL cover prerequisites, private configuration, build/start/stop, explicit initialization and upgrade, logs, port overrides, readiness troubleshooting, and data retention. Destructive verification cleanup SHALL be limited to resources created by its isolated project; ordinary shutdown SHALL retain volumes.

#### Scenario: Port conflict and cleanup
- **WHEN** a required published port is occupied
- **THEN** startup reports the conflict without stopping unrelated processes and documentation provides an override
- **AND** subsequent verification cleanup removes only its own labeled resources

### Requirement: Deferred background processing
The default environment SHALL run automatic evidence validation and normalization. Configured application analysis sync SHALL run a real recoverable process for story 039; durable workflow execution remains owned by 045 and business pipeline integration by 050. No sleeping placeholder or restarting one-shot diagnostic SHALL be presented as a working background consumer.

#### Scenario: Inspect initial process topology
- **WHEN** the developer inspects the configured environment and its guide
- **THEN** it identifies the synchronous diagnostic, evidence validator, normalizer, application sync process and durable workflow worker, including the separate business pipeline integration boundary

### Requirement: One-command developer startup
The project SHALL provide one documented developer command that builds, prepares private configuration, starts services, explicitly initializes the selected Compose database, checks dependencies, and prints UI/inbox URLs. Repeating it SHALL preserve credentials and data. A companion stop command SHALL retain volumes.

#### Scenario: Start for manual review
- **WHEN** a developer runs the launcher with Docker available
- **THEN** the environment is initialized and functionally checked before ready URLs are printed
- **AND** a repeated launch preserves existing credentials and a normal stop retains volumes

### Requirement: Safe legacy test-profile cleanup
Developer startup SHALL remove only recognizable unused legacy test-profile directories in the checkout. It SHALL preserve persistent and selected configuration, mounted profiles, symlinks and unexpected contents. If Docker inventory is unavailable or verification volumes remain, cleanup SHALL preserve test profiles.

#### Scenario: Clean obsolete verification credentials
- **WHEN** startup finds a recognized legacy test profile with no Docker usage or retained verification volumes
- **THEN** it removes that test profile while preserving persistent configuration

#### Scenario: Preserve potentially needed credentials
- **WHEN** a profile is selected, mounted, unrecognized, or its usage cannot be established
- **THEN** cleanup leaves it untouched

### Requirement: Ordinary environment has no reset
The ordinary Compose environment SHALL keep having no reset command, and demo tooling SHALL NOT operate on it. Ordinary preparation SHALL refuse a private folder that holds a demo claim, without writing any file.

#### Scenario: Ordinary preparation with a demo folder
- **WHEN** ordinary `prepare` or `./scripts/compose.sh` is pointed at a demo private folder
- **THEN** it exits non-zero, and the folder is unchanged

#### Scenario: Reset requested for the ordinary project
- **WHEN** a developer looks for a way to reset the ordinary project
- **THEN** no command offers it, and documentation points to the separate demo environment and the disposable harness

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

### Requirement: Configured integrated business capability
Configured local and demo environments SHALL run the real durable business executor and recoverable application promotion with runtime-only capabilities. Readiness SHALL distinguish compatible schemas, worker heartbeat, supported pipeline versions and unavailable business execution from API liveness. Startup SHALL NOT migrate, install policy, activate providers or expose evidence mounts to the workflow.

#### Scenario: Ready owner pipeline
- **WHEN** explicit upgrades and organization policy provisioning are complete and compatible workers are running
- **THEN** business capability reports supported real execution and an ordinary owner CSV/EML submission progresses without an operator execution or promotion command

#### Scenario: Business executor unavailable
- **WHEN** the executor is disabled, incompatible or lacks a current worker heartbeat
- **THEN** readiness reports the affected capability and submission fails safely without claiming reconciliation readiness or using a skeleton fallback

### Requirement: Integrated business lifecycle containment
Ordinary restart SHALL retain business envelopes, attempts, stored results and pending promotion. Shutdown and owned demo reset SHALL fence and quiesce workflow execution and application sync/promotion before replacing target state. Verification SHALL use disposable owned resources and preserve neighboring environments and evidence.

#### Scenario: Restart between storage and acceptance
- **WHEN** configured services restart after workflow completion or result storage but before accepted outcome publication
- **THEN** retained work resumes with the original request and result identities and no duplicate outcome effects

#### Scenario: Reset races execution or promotion
- **WHEN** owned demo reset starts while a business child or promotion transaction is active
- **THEN** those processes are stopped or fenced before replacement, obsolete work cannot mutate the replacement target, and unrelated resources remain intact
