## ADDED Requirements

### Requirement: Explicit owner case rerun

The case workspace SHALL allow an owner to confirm a single-invoice rerun for a
stale analysis or an execution failure when the case is eligible. It SHALL bind
the request to current case readiness and the displayed case version.

#### Scenario: Queue a fresh check after a correction
- **WHEN** an owner opens a stale case and confirms a ready rerun
- **THEN** the workspace submits one version-bound request for the displayed invoice
- **AND** a matching receipt shows that the request is queued and offers a fresh case read

#### Scenario: Prevent an ineligible fresh rerun
- **WHEN** the case is rejected, queued or running, readiness is blocked, or the viewer lacks owner authority
- **THEN** the workspace does not offer a fresh rerun submission

#### Scenario: Recover an uncertain enqueue
- **WHEN** a dispatched rerun does not return a validated receipt or a definite rejection
- **THEN** the owner can retry the same command and key with fresh proof
- **AND** the workspace does not submit another command automatically
