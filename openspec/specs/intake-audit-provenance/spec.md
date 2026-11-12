# intake-audit-provenance Specification

## Purpose

Preserve inspectable intake history and source-backed field provenance across upload, security validation and structured normalization without exposing secrets or granting business authority.

## Requirements

### Requirement: Attributable intake events
Intake admission, cleanup, security-validation claims/outcomes and normalization claims/outcomes SHALL retain immutable event identity, tenant, server timestamp, actor kind and correlation identity. Known batch, occurrence, document, processing attempt and client/request/session identities SHALL remain linked. Service actions SHALL remain distinct from the submitting actor; unknown historical context SHALL remain explicit.

#### Scenario: Owner upload followed by processing
- **WHEN** an owner admits evidence and services validate and normalize it
- **THEN** history connects the owner admission to distinct service events through stable evidence identities and records their separate timestamps

#### Scenario: Client context where relevant
- **WHEN** an intake event originates from an established client upload session
- **THEN** its stored client/request/session links remain tenant-consistent without treating the client as an owner or creating new client access functionality

### Requirement: Atomic append-only publication
New audit events and field provenance SHALL commit atomically with the database transition or normalized publication they describe. Replays SHALL NOT duplicate logical publication or provenance. Reclaimed processing attempts SHALL remain distinguishable; obsolete claims SHALL publish neither outcomes nor provenance. Runtime roles SHALL NOT rewrite committed history.

#### Scenario: Interrupted publication and retry
- **WHEN** publication fails midway and recovery retries
- **THEN** no partial successful history or provenance is visible and the retry publishes one logical result

#### Scenario: Stale worker
- **WHEN** an expired claimant completes after another claim becomes current
- **THEN** it adds no completed outcome or field provenance

### Requirement: Complete deterministic field lineage
Each retained CSV/EML normalization reference SHALL have stable inspectable provenance with evidence/reference identity, field path, exact cited raw text, source location, adapter/schema and method versions, source normalization context and recording timestamp. Normalized text SHALL remain separate. Unmapped rows and metadata without a source row SHALL remain representable without invented business identities.

#### Scenario: Invalid key and valid sibling field
- **WHEN** a CSV row has an invalid grouping key but retains mapped cell references
- **THEN** every retained reference has attributable provenance despite the lack of a usable business grouping

#### Scenario: Email without a source row
- **WHEN** normalization retains a unique email header and canonical body reference
- **THEN** their provenance preserves exact header/body locations and cited text without requiring a fabricated CSV row

### Requirement: Honest uncertainty and classification
Deterministic provenance SHALL identify its method without asserting probabilistic confidence or business correctness. Uncertainty SHALL distinguish not-applicable from unknown and assessed uncertainty. Existing missing, malformed, unsupported, ambiguous and conflicting findings SHALL remain linked to the evidence context without silently choosing values.

#### Scenario: Conflicting invoice date
- **WHEN** retained rows disagree on invoice date
- **THEN** both citations and the conflict finding remain inspectable and neither citation becomes a confidently selected date

### Requirement: Reproducible citation locations
CSV provenance SHALL retain 1-based record numbers counting the header and exact columns. EML provenance SHALL preserve unique raw header references or zero-based exclusive-end Unicode canonical-body offsets and normalization version. Cited raw text SHALL reproduce the retained source reference exactly; PDF page/optional-box locations SHALL remain representable for later extraction.

#### Scenario: Multiline CSV and Unicode email
- **WHEN** a quoted CSV cell spans physical lines or an EML body contains Unicode and canonicalized line endings
- **THEN** provenance preserves logical CSV records and Unicode offsets rather than physical-line or byte indices

### Requirement: Safe event metadata
Audit metadata SHALL use an event-specific allowlist of bounded identifiers, versions, counts and safe reasons. It SHALL exclude passwords, tokens, code verifiers, cookies, authorization/CSRF values, private storage paths/keys and raw evidence content. Raw citation text SHALL be available only in the authorized provenance response, never copied into audit metadata or diagnostic logs.

#### Scenario: Hostile evidence and credentials
- **WHEN** request headers, filenames or evidence contain secret-like or attacker-controlled text
- **THEN** audit writers retain only allowed context and do not serialize those inputs into events or logs

### Requirement: Scoped inspection authority
Batch audit and document provenance GET APIs SHALL permit current owner, reviewer and viewer memberships in the selected organization using transaction-bound read authority. Invalid sessions SHALL return 401, forbidden membership 403, foreign/missing resources indistinguishable 404 and unavailable authority 503 before returning private metadata. Responses SHALL be no-store with safe correlated errors.

#### Scenario: Foreign and missing resources
- **WHEN** an A-authorized reader requests B-owned or absent evidence under A
- **THEN** both requests return the same safe 404 shape apart from correlation identifiers and reveal no history or citations

#### Scenario: Revoked or upload-only credentials
- **WHEN** membership is revoked before authorization or only upload credentials are presented
- **THEN** the read is denied under the existing authority rules without provenance disclosure

### Requirement: Bounded reproducible inspection
Inspection SHALL use bounded keyset pages with deterministic timestamp/identity ordering, stable continuation boundaries and scope-bound cursors. Audit responses SHALL omit raw content. Provenance SHALL return explicit availability and processing context; staged, rejected or unvalidated evidence SHALL expose no raw citations, while supported validated originals with no fields SHALL return an explicit empty/deferred/failed state.

#### Scenario: Concurrent event insertion
- **WHEN** new events arrive while a reader continues a page sequence
- **THEN** the sequence remains bounded and does not repeat or skip pre-existing entries within its captured upper boundary

#### Scenario: Deferred PDF and rejected evidence
- **WHEN** a reader inspects deferred validated PDF or security-rejected evidence
- **THEN** PDF reports deferred provenance without invented fields and rejected evidence returns no raw citations

### Requirement: Recoverable historical adoption
Existing retained references SHALL acquire provenance idempotently without reparsing originals or changing source/typed identities. Historical events SHALL remain unchanged; recoverable links SHALL be retained separately and unrecoverable actor/attempt/time context SHALL remain unknown. Recording time SHALL NOT be represented as original processing time.

#### Scenario: Interrupted backfill
- **WHEN** migration/backfill stops and is resumed against populated normalization output
- **THEN** every original reference survives with at most one provenance mapping and no manufactured historical event

### Requirement: Preserve downstream boundaries
This capability SHALL preserve original-content retrieval, normalization and security contracts. It SHALL NOT finalize batches, create cases, perform extraction or analysis, confirm matches or authorize payment. No provenance result SHALL itself confer business or client authority.

#### Scenario: Successful provenance publication
- **WHEN** valid invoice fields receive deterministic provenance
- **THEN** evidence remains in its existing intake state and no case, clearance, analysis or payment authorization is created
