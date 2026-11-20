## ADDED Requirements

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
