## MODIFIED Requirements

### Requirement: Integrated business execution
Supported application business requests SHALL execute source-aware extraction, exact-first matching, deterministic reconciliation and grounded explanation against their frozen evidence. Skeleton, scripted observations and verification peers SHALL NOT substitute for these stages or establish accepted reconciliation outcomes.

#### Scenario: Supported owner input
- **WHEN** a supported owner CSV invoice and reference snapshot is durably executed
- **THEN** the result contains real computed checks and grounded explanations from the delivered business stages, preserving exact decimals, unknowns and uncertainty

#### Scenario: Unsupported business mapping
- **WHEN** an envelope contains unsupported versions, PDF evidence outside the released PDF transport or an unmappable source structure
- **THEN** execution fails explicitly without dropping evidence, switching to skeleton execution or emitting a fabricated business result

#### Scenario: Supported PDF business execution
- **WHEN** a new PDF-capable frozen owner request executes in approved OpenAI extraction mode
- **THEN** validated recorded PDF fields feed deterministic matching, reconciliation and grounded explanation with exact source lineage and no model clearance authority

## ADDED Requirements

### Requirement: Durable extraction provider boundary
Integrated PDF extraction SHALL dispatch only through a credential-owning supervisor with durable pre-dispatch call and maximum-cost reservations. Parser/graph children SHALL receive no credentials, application database capability or original-storage mount. All attempts, retries and concurrent jobs SHALL obey frozen document/batch/authorized-run limits and current lease authority.

#### Scenario: Budget race
- **WHEN** concurrent document extractions compete for the remaining batch or authorized-run allowance
- **THEN** atomic reservation permits only calls within both request and spending ceilings and rejects excess work before dispatch

#### Scenario: Lease lost during provider response
- **WHEN** a supervisor loses its extraction claim or job lease during a call
- **THEN** it cannot publish an authoritative extraction/result, the dispatched reservation remains accounted for and recovery cannot duplicate that call

### Requirement: Safe extraction usage and metadata
Provider records SHALL accept only bounded validated model/status metadata and nonnegative integer token usage, excluding booleans. Invalid/missing usage SHALL remain unknown and retain conservative reservations. Failure recording SHALL preserve dispatch accounting and the original safe error even when a full record cannot be built; invalid metadata SHALL NOT enter user-visible output.

#### Scenario: Hostile or malformed provider response
- **WHEN** a response supplies negative, boolean or malformed usage, or arbitrary model/status text
- **THEN** it cannot complete as a valid extraction, its dispatch remains counted and safe failure metadata replaces uncontrolled text

#### Scenario: Usage absent after dispatch
- **WHEN** a dispatched request returns no trustworthy usage or cannot be durably recorded
- **THEN** it remains conservatively charged against reserved limits and does not receive a free retry or fabricated zero usage

### Requirement: Offline verification of recorded PDF extraction
Workers, supervisors and application import SHALL verify recorded extraction against exact frozen bytes, parser/preparation identity, field support and correction lineage without provider calls. Forged citations, changed values and omitted blockers SHALL fail verification. Completed records SHALL remain immutable and reusable without exposing raw provider responses publicly.

#### Scenario: Genuine citation identity with changed value
- **WHEN** a recorded field changes its interpreted value but keeps a valid source identifier
- **THEN** semantic replay rejects it rather than trusting identifier membership alone

#### Scenario: Retry and ordinary unchanged rerun
- **WHEN** a completed extraction is needed again with identical document/configuration identity
- **THEN** recorded evidence is replayed locally and no model request is made

### Requirement: Complete PDF batch reconciliation context
Every target SHALL use the same complete frozen invoice/reference registry and validated extraction set for shared checks, including retained rejected members. Missing extraction SHALL remain explicit uncertainty or processing failure and SHALL NOT remove registry members or imply passing checks. Capacity overflow SHALL fail explicitly without splitting the logical reconciliation context.

#### Scenario: Cross-document quantity or duplicate check
- **WHEN** invoices from separate PDF documents share a PO line or invoice identity
- **THEN** reconciliation evaluates them together under the existing shared-demand and duplicate rules with stable shared findings

#### Scenario: Sibling extraction fails
- **WHEN** one registry member cannot be extracted
- **THEN** checks that depend on its unknown identity or demand cannot establish clearance by treating that member as absent

### Requirement: Integrated PDF acceptance evidence
Offline acceptance SHALL exercise real durable application/workflow boundaries using synthetic evidence and controlled provider responses. A separately authorized live browser-to-provider-to-persisted-result smoke SHALL record supported, missing-field and outage behavior, actual model/versions/usage and declared request/retry/spend limits. Standalone evidence SHALL NOT establish integrated success.

#### Scenario: Offline first
- **WHEN** implementation checks run without paid authorization
- **THEN** authorization, corruption, lease/restart, stale/correction, replay and idempotent-import checks use zero real provider calls and report live acceptance as pending

#### Scenario: Authorized live smoke
- **WHEN** bounded live acceptance is explicitly authorized with model, current pricing and total limits
- **THEN** the real owner flow produces persisted cited fields, missing-field blockers and truthful outage state without exceeding authorized calls or spending
