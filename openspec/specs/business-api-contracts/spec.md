# business-api-contracts Specification

## Purpose

Define reusable business API representations that keep case state, evidence identity, analysis context and mutation retries consistent with storage and synthetic-fixture semantics before endpoint implementation.

## Requirements

### Requirement: Separate case state dimensions
The case-state foundation SHALL represent processing, accepted-analysis freshness, current business outcome and last accepted outcome separately. It SHALL preserve prior current outcomes through unchanged reruns, including failed reruns, without deriving business success or review status from processing alone.

#### Scenario: Unchanged rerun fails
- **WHEN** a contract example has a current accepted auto-clearance and a failed rerun on unchanged inputs
- **THEN** processing is failed while freshness remains current and current outcome remains auto_cleared

### Requirement: Stale outcome and rejection precedence
A non-rejected case with stale accepted analysis SHALL expose a null current outcome, preserve the last accepted outcome, and prohibit closure. A never-analyzed case SHALL expose pending rather than a stale outcome. Rejection SHALL remain authoritative regardless of processing or freshness; stale SHALL NOT be a business outcome value.

#### Scenario: New evidence after clearance
- **WHEN** a contract example represents changed evidence after an accepted clearance
- **THEN** current outcome is null, previous clearance is historical, freshness is stale and closure is false

#### Scenario: Rejected case receives a late result
- **WHEN** a state example represents rejection followed by an old successful processing result
- **THEN** rejection remains the effective outcome and the example does not reopen the case

### Requirement: Check observations retain execution meaning
Check schemas SHALL distinguish execution state from completed result and issue category. A result SHALL exist exactly when execution is completed. Input, unsupported and processing issues SHALL NOT be treated as ordinary business discrepancies solely because a check failed or could not run.

#### Scenario: Incomplete and unsupported checks
- **WHEN** an example check is processing_failed or a completed compatibility check detects an unsupported unit
- **THEN** the incomplete check has no result, while the completed check can fail with an unsupported issue category

### Requirement: Distinct evidence identities
Business contracts SHALL distinguish occurrence/document/source-record UUIDs, source-provided identifiers and keys, content hashes and evaluation-only fixture identities. Source grouping SHALL be per document and source record key; hashes SHALL NOT merge separate occurrences. Runtime evidence schemas SHALL exclude answer labels, family/split metadata and generator seeds.

#### Scenario: Identical documents in separate ingestions
- **WHEN** two contract examples use identical hashes in separate occurrences
- **THEN** their application identities remain distinct and neither exposes fixture labels or expected outcomes

### Requirement: Versioned analysis metadata
Analysis metadata SHALL distinguish logical request identity, case input revision, batch context version, case concurrency version and schema/Business Pack/rule/graph versions. Evidence references SHALL carry source identities and source-location variants. Metadata SHALL NOT imply that a complete business graph or durable submission endpoint is implemented.

#### Scenario: Old analysis after correction
- **WHEN** an example analysis refers to an earlier input revision than the current case
- **THEN** the two revisions remain distinguishable without overwriting or conflating case concurrency and run identity

### Requirement: Scoped mutation retries
The planned intake contract SHALL scope idempotency by organization and intake scope. Same-key/same-payload retries SHALL reuse the occurrence identity; changed payload SHALL conflict. A distinct key SHALL represent a distinct ingestion even for identical bytes. Client organization/scope SHALL come from authorized server context, not an untrusted body claim.

#### Scenario: Repeat and changed upload
- **WHEN** examples repeat an intake key with the same content or reuse it with changed content
- **THEN** the first example reuses its occurrence and the second specifies conflict with no new ingestion

#### Scenario: Identical bytes with a new key
- **WHEN** a new intake key is used for byte-identical evidence
- **THEN** the contract represents a separate occurrence available for duplicate review

### Requirement: Optimistic concurrency and durable request retries
Mutation examples SHALL distinguish case-version conflicts from changed-payload idempotency conflicts. Workflow resubmission SHALL retain the logical request UUID and immutable input. Retry semantics SHALL NOT claim exactly-once execution, implement queueing, or make the synchronous diagnostic idempotent.

#### Scenario: Decision races a correction
- **WHEN** an example mutation has a new idempotency key but an outdated expected case version
- **THEN** its specified conflict is a version conflict, not a successful replay

### Requirement: Explicit fixture alignment handoff
Story 008 SHALL deliver a field/value mapping and executable contract examples for fixture alignment M2, M7 and M9. It SHALL distinguish proposed HTTP choices, storage support and recorded owner agreement. Publishing this mapping SHALL NOT automatically mark 016 complete or rewrite its owner decisions.

#### Scenario: Handoff to fixture story
- **WHEN** 008 is reviewed
- **THEN** reviewers can trace stale outcome, enum names, decimals, identifier exchange and intake retries to concrete schemas and examples, with any remaining owner review explicitly recorded
