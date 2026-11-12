# Spec Delta

## ADDED Requirements

### Requirement: Atomic finalization publication
A successful batch finalization SHALL atomically persist an immutable receipt, included/excluded document membership, finalized states and timestamps for included documents, ready batch state and one attributable audit event. Any failure before commit SHALL expose none of these effects. Finalization SHALL preserve source, typed, provenance and ordered admission identities and SHALL NOT create cases or invoke analysis.

#### Scenario: Failure during database publication
- **WHEN** a failure occurs after some finalization changes but before commit
- **THEN** all changes roll back, no successful receipt or event exists, and a later valid request can finalize once

#### Scenario: Concurrent finalizers
- **WHEN** two writers finalize the same batch concurrently
- **THEN** at most one receipt and transition commit, equal-key equal-payload requests reuse that receipt and competing identities conflict

### Requirement: Retained exclusions and immutable ready membership
Excluded files SHALL remain attached to their original batch and ingestion occurrence for inspection but SHALL NOT belong to ready evidence membership. Exclusion SHALL NOT delete admitted originals, rewrite failure or validation history, grant content access or alter source identities. Downstream consumers SHALL distinguish admitted batch inventory from finalized included evidence.

#### Scenario: Excluded malware-rejected document
- **WHEN** a terminal security-rejected file is excluded from a successful finalization
- **THEN** inspection retains its identity and safe failure while content retrieval and downstream ready-evidence selection cannot treat it as usable

### Requirement: Finalization validation authority and filesystem boundary
Finalization SHALL recheck current validation attestations and intake authority at commit and reject disabled or fenced authority. It SHALL NOT move, delete or rewrite original files or claim database/filesystem atomicity. Later content and processing reads SHALL still verify original byte integrity; a finalization receipt SHALL never bypass current security checks.

#### Scenario: Validation fence races promotion
- **WHEN** an administrative fence or attestation change becomes effective before finalization commits
- **THEN** promotion fails without a ready batch, partial document transition or successful receipt

#### Scenario: Missing original after finalization
- **WHEN** a finalized original is missing or changed
- **THEN** downstream reading fails safely under existing integrity checks despite the historical successful finalization receipt

### Requirement: Safe finalization lineage
Finalization history SHALL preserve actor, organization, batch, receipt identity, correlation and commit time with bounded safe counts and versions. Included/excluded membership SHALL be durable and inspectable under current read authority. Audit metadata SHALL exclude raw evidence, filenames, private storage identifiers and credentials; failed requests SHALL NOT masquerade as successful transitions.

#### Scenario: Receipt inspected after restart
- **WHEN** an authorized reader inspects a finalized batch after API restart
- **THEN** the same receipt and membership remain visible with attributable safe history and no private paths or secrets
