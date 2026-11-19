# Spec Delta

## ADDED Requirements

### Requirement: Authenticated durable submission
Enabled durable workflow endpoints SHALL require service authentication. POST `/internal/v1/runs` SHALL validate a bounded, versioned 044 snapshot and commit its immutable job before returning 202. Invalid input SHALL create no job. Disabled durable processing SHALL remain unavailable without affecting diagnostics.

#### Scenario: Durable acceptance survives restart
- **WHEN** an authenticated valid submission receives 202 and the API restarts
- **THEN** the same request remains queryable and eligible for execution without resubmission

#### Scenario: Unauthorized or invalid submission
- **WHEN** authentication is absent or invalid, or the authenticated body is oversized, unsupported or schema-invalid
- **THEN** submission fails with a correlated error and no job is created

### Requirement: Immutable request replay
Submission SHALL use the payload request UUID as logical identity. Semantically equal validated JSON with that identity SHALL reuse the original job without resetting attempts or state. Changed payload, organization or version metadata SHALL return 409. A new logical request SHALL have a new UUID.

#### Scenario: Lost acceptance response
- **WHEN** concurrent callers submit the same validated payload and UUID, including after a lost response
- **THEN** all successful responses identify one persisted job and no duplicate execution budget is created

#### Scenario: Changed retry or terminal replay
- **WHEN** a caller changes evidence under an existing UUID or replays an exhausted request unchanged
- **THEN** changed evidence conflicts and unchanged replay retains the terminal failure and attempt count

### Requirement: Committed bounded queue claims
An eligible queued or expired job SHALL be claimed atomically in a short transaction with a fresh lease token, increasing generation and attempt number. Claims SHALL skip locked jobs. The claim SHALL commit before graph, evidence, network or model work starts. No database transaction SHALL remain open across that work.

#### Scenario: Competing consumers
- **WHEN** two consumers claim from a queue containing one eligible request
- **THEN** only one obtains its current lease and only that consumer starts the claimed execution

#### Scenario: External work blocks
- **WHEN** an execution is paused inside an adapter
- **THEN** another database session can inspect the committed running job and claim another eligible job without waiting for that execution's transaction

### Requirement: Independent lease maintenance
Lease renewal SHALL continue independently of graph progress through short transactions. Renewal, progress, retry and completion writes SHALL require the running job's current token, generation and unexpired lease. Lost or unconfirmed ownership SHALL stop further execution and suppress publication.

#### Scenario: Slow stage with healthy worker
- **WHEN** a stage runs longer than one lease interval while renewal remains healthy
- **THEN** the worker retains ownership without requiring that stage to finish to renew

#### Scenario: Expired worker before replacement
- **WHEN** a lease expires without a replacement having claimed it
- **THEN** the former worker cannot renew, publish output, schedule retries or change progress

#### Scenario: Replacement fences old execution
- **WHEN** an expired request is reclaimed and its former execution later returns
- **THEN** its old token or generation cannot affect the replacement attempt or its output

### Requirement: Bounded durable failure scheduling
Each logical request SHALL allow at most three executions. Only transient processing failure or lost-worker recovery SHALL schedule another attempt with increasing bounded backoff. Permanent validation, reference or authorization failures and execution deadline exhaustion SHALL terminate. Successful review results and explanation fallback SHALL complete without retry.

#### Scenario: Transient failure exhausts budget
- **WHEN** three executions fail transiently
- **THEN** status exposes terminal failure and no fourth execution can be claimed, including after process restart

#### Scenario: Crash on final execution
- **WHEN** the third execution loses its lease without recording an outcome
- **THEN** recovery records terminal lease exhaustion rather than leaving the request running indefinitely

#### Scenario: Review result and permanent failure
- **WHEN** a valid graph result contains blockers or fallback, or execution encounters a permanent invalid reference
- **THEN** the valid result completes with its limitations and the invalid reference fails terminally, with neither scheduling another execution

### Requirement: Durable status and attempt evidence
Authenticated GET `/internal/v1/runs/{request_id}` SHALL expose queued, running, completed or failed processing state, attempt count, scheduling, bounded progress, and sanitized failure/attempt metadata. Only completed jobs SHALL expose a validated correlated result. Unknown requests SHALL return 404. Credentials, lease tokens, raw exceptions and raw input snapshots SHALL NOT appear in status or routine logs.

#### Scenario: Execution failed
- **WHEN** a request becomes terminally failed
- **THEN** polling exposes a stable error code and bounded attempt history without a completed result or an ordinary business-check failure

#### Scenario: Validated demonstration completion
- **WHEN** the 044 runner completes and output correlation and lineage validate
- **THEN** status retains request and revision identities, actual attempt metadata and explicit demonstration/stub limitations with production eligibility false

### Requirement: Durable graph isolation and budget evidence
Durable execution SHALL use the credential-free 044 runner without granting business-write authority. Each execution SHALL retain the existing 180-second deadline and six-provider-attempt budget. Attempt records SHALL distinguish execution from provider attempts and preserve observed dispatch metadata; crash-incomplete observations SHALL be marked incomplete rather than invented.

#### Scenario: Worker dies during provider dispatch
- **WHEN** the worker dies before persisting complete dispatch metadata
- **THEN** its execution still consumes one of three attempts and history identifies incomplete observations, while recovery uses the unchanged snapshot

#### Scenario: Corrupt output or business action
- **WHEN** output has a foreign citation or mismatched revision, or evidence asks for approval or payment
- **THEN** corrupt output is rejected, no completed result is published, and no approval, payment or application mutation is performed
