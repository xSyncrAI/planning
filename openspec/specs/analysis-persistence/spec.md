# analysis-persistence Specification

## Purpose

Define durable analysis context and execution ownership so accepted case outcomes remain reproducible across reruns, concurrent decisions, changed batch evidence and worker failures without granting workflows business authority.

## Requirements

### Requirement: Immutable analysis inputs
Each analysis request SHALL identify immutable case input, batch context, rules, schema and Business Pack versions. Frozen batch context SHALL preserve reference records, eligible-receipt inputs, the invoice registry including rejection state, and candidate links with confirmation state. Later writes SHALL NOT mutate prior analysis inputs.

#### Scenario: New receipt during analysis
- **WHEN** a receipt is added while an earlier analysis is running
- **THEN** a new context version represents that evidence and the earlier request still reproduces its original receipt context

### Requirement: Independent revision dimensions
Case input revision, batch context version, request/run identity and case concurrency version SHALL remain distinct. An unchanged rerun SHALL create a new run without falsely changing inputs or making an accepted current analysis stale.

#### Scenario: Unchanged rerun fails
- **WHEN** a rerun uses unchanged case inputs, context and rules but fails
- **THEN** the failed processing attempt remains visible and the earlier accepted current analysis remains available with unchanged closure eligibility

### Requirement: Durable dispatch and idempotent import
Request creation and active-case assignment SHALL commit atomically before dispatch. Retries SHALL use the same request identity and payload. Result acceptance SHALL validate request, input/context versions and current authoritative case state, import once, and commit case/history changes atomically without holding a transaction across network calls.

#### Scenario: Late result after correction
- **WHEN** an older result arrives after a case correction or context change
- **THEN** it remains historical and cannot replace the current accepted result or close the case

#### Scenario: Repeated import
- **WHEN** the same accepted result is imported again
- **THEN** it creates no duplicate outcome or history effects

### Requirement: Shared checks and participation
A shared quantity check SHALL have one result for its analysis context, PO-line scope and check type, with explicit participating cases and lines. It SHALL retain confirmed, potential and unbounded demand information without allocating or reserving receipts.

#### Scenario: Two invoices exceed receipts
- **WHEN** two 40-unit invoices share a PO line with 50 eligible units received
- **THEN** both cases reference the same 30-unit shortfall rather than reporting two independent 30-unit exposures

### Requirement: Independent state dimensions
Storage SHALL distinguish processing, freshness, check execution, completed check result, issue category and business outcome. Previous clearance SHALL remain history when inputs change; rejection SHALL take precedence independently of processing success. Final public API vocabulary SHALL be aligned with story 008.

#### Scenario: First run fails
- **WHEN** a case's first analysis fails before a required check completes
- **THEN** the case remains pending, processing failure is visible and the incomplete check has no pass or ordinary fail result

### Requirement: Rejection changes shared context
Rejection SHALL preserve the invoice in detection history while excluding its demand from a new affected context. Affected cases SHALL become stale until evaluated against the new context. Rejecting one case SHALL NOT automatically resolve another case's duplicate issue.

#### Scenario: Duplicate rejected while pending
- **WHEN** an authorized reviewer rejects a pending duplicate
- **THEN** the rejection remains authoritative, late results cannot reopen it and the retained case still requires its own applicable duplicate resolution

### Requirement: Fenced durable workflow execution
Jobs SHALL persist request identity, immutable input, attempts, scheduling, current lease ownership and final result or failure. Only the current valid lease holder SHALL update progress or commit execution output. Retries SHALL be bounded, and execution SHALL NOT perform payment or reviewer decisions.

#### Scenario: Expired worker returns
- **WHEN** a worker loses its lease and later returns after a replacement attempt has claimed the job
- **THEN** its progress and result writes are rejected and the replacement attempt remains authoritative

### Requirement: Design acceptance evidence
Story 005 SHALL deliver a consistent ERD, data dictionary, reference DDL and ownership/verification matrix covering identity, intake, evidence, cases, analysis, decisions and audit. Reference DDL SHALL be checked in an isolated PostgreSQL environment; it SHALL NOT constitute migration rollout or runtime feature completion.

#### Scenario: Design handed to migration story
- **WHEN** 005 is submitted for review
- **THEN** reviewers can trace the schema to acceptance and fixture interfaces, inspect PostgreSQL verification evidence and distinguish unresolved owner alignment from verified design behavior
