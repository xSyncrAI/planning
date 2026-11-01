# shared-http-contracts Specification

## Purpose

Provide independently consumable, versioned HTTP agreements that preserve exact values, trace requests across services, and detect incompatible changes before applications are released.

## Requirements

### Requirement: Truthful versioned publication
The project SHALL publish separate deterministic OpenAPI snapshots for implemented application and workflow APIs and a clearly marked contract-only business foundation. Planned components SHALL NOT add runtime routes or appear as implemented operations. Released artifacts SHALL identify their version and owning service.

#### Scenario: Inspect a release
- **WHEN** a developer inspects the released artifacts and running API documentation
- **THEN** implemented snapshots match delivered routes and the business foundation is identified as planned reusable schemas
- **AND** account, intake, case and durable-run routes do not appear as implemented solely because schemas exist

### Requirement: Explicit live error schemas
Implemented snapshots SHALL document the actual demo success, validation and handled-failure status/body shapes. Adding contract publication SHALL preserve existing demo bodies, status codes, health behavior and independent database-free startup.

#### Scenario: Existing diagnostic consumer
- **WHEN** the diagnostic succeeds, receives invalid input, or encounters an upstream or execution failure
- **THEN** its existing body/status contract remains usable and its documented schema describes the corresponding response

### Requirement: Exact scalar representations
Business schemas SHALL distinguish application UUIDs, exact source identifiers, opaque keys and positive revision counters. Usable decimal values SHALL cross HTTP as finite plain decimal strings without float coercion or input rounding. Malformed or unsupported source values SHALL remain raw evidence rather than being silently converted to usable values.

#### Scenario: Precision and identity boundaries
- **WHEN** examples contain a numeric JSON amount, excess meaningful quantity precision, an unknown amount, and a supplier source identifier
- **THEN** the invalid usable amounts are rejected, unknown remains null, and the source identifier is not interpreted as an application UUID

### Requirement: Common planned errors
The business foundation SHALL define a non-sensitive error envelope with a stable code, transport correlation ID and optional field-level codes, plus an explicit status/code catalogue for authentication, authorization, validation, conflict, throttling and dependency failures. Authentication errors SHALL NOT choose session transport or expose account existence.

#### Scenario: Authentication and conflict examples
- **WHEN** a consumer validates planned unauthenticated, forbidden, invalid-input and changed-payload examples
- **THEN** the catalogue distinguishes their status/code pairs without including credentials, raw source text or internal exception details

### Requirement: Live transport correlation
Delivered health/demo HTTP routes SHALL return a canonical UUID in X-Correlation-ID, preserving one valid incoming value or generating one for missing, malformed or duplicate values. The application SHALL forward it to its workflow call. Correlation SHALL remain distinct from logical analysis identity and idempotency keys and SHALL NOT confer authorization.

#### Scenario: Three-service round trip
- **WHEN** the browser submits a demo with a valid correlation header
- **THEN** the application and workflow responses carry that correlation ID while existing demo request IDs and response bodies remain unchanged

#### Scenario: Invalid header and handled error
- **WHEN** a request omits the header or supplies invalid or duplicate values and encounters validation or a handled dependency failure
- **THEN** a generated valid correlation ID is returned without reflecting the invalid header content

### Requirement: Bounded call and retry conventions
Contracts SHALL document finite call deadlines, timeout/unavailable distinctions and which operations are retryable. A timeout SHALL NOT imply that a mutation failed to commit. The diagnostic SHALL remain synchronous with no automatic retry; future mutation retries SHALL preserve their operation identity and payload.

#### Scenario: Timed-out mutation example
- **WHEN** a consumer handles a timeout after submitting a planned mutation
- **THEN** its documented recovery reuses the scoped retry identity or retrieves status rather than silently creating a new operation

### Requirement: Reproducible contract checking
Documented checks SHALL compare canonical snapshots with generated schemas, validate references/examples and verify consumer copies against a release manifest. Checking SHALL NOT rewrite or bless a release. Each service SHALL run its own checks without importing another application's Python code or requiring databases or model credentials.

#### Scenario: Accidental response change
- **WHEN** a developer changes a demo response field without explicitly producing a reviewed release
- **THEN** the local contract check fails with the affected artifact identified and leaves released snapshots untouched

### Requirement: Conservative compatibility policy
Contract releases SHALL identify breaking wire changes separately from additive operations or documentation changes. Changes incompatible with strict existing consumers SHALL require a new incompatible contract version and an explicit migration plan. Unsupported schema comparisons SHALL require review rather than being reported compatible.

#### Scenario: Strict consumer rejects an added field
- **WHEN** a candidate release adds a field to a closed response object, removes an operation, changes a status/type or expands a consumed result enum
- **THEN** compatibility checks reject an in-place compatible release

#### Scenario: New independent operation
- **WHEN** a candidate adds an independent operation while preserving all existing wire contracts
- **THEN** it can be identified as additive for a reviewed minor release without modifying the prior release
