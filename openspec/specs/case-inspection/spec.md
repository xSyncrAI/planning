# case-inspection Specification

## Purpose

Provide authorized, bounded inspection of persistent invoice cases and their evidence, accepted analysis and history for review queue and case workspace consumers.

## Requirements

### Requirement: Current organization read authority
Case reads SHALL require current owner, reviewer or viewer membership in the requested organization. Missing and foreign case identities SHALL be indistinguishable under authorized organization access. Responses SHALL exclude private storage paths, credentials and evaluation labels.

#### Scenario: Foreign case lookup
- **WHEN** a member requests a case belonging to another organization
- **THEN** the response is the same not-found response as an unknown case and exposes no case metadata

#### Scenario: Revoked membership
- **WHEN** membership is revoked before read authorization
- **THEN** case data is denied even if the session previously read the case

### Requirement: Filtered bounded case collection
The list API SHALL return bounded deterministic cursor pages supporting status, exception type, supplier and batch filters and invoice/supplier/PO text search. Filters SHALL compose with organization scope. Malformed, duplicate or unknown parameters and cursors bound to different filters or organizations SHALL be rejected.

#### Scenario: Combined filters
- **WHEN** a reader selects review-required cases of a specified type and supplier in one batch
- **THEN** only matching cases are returned in deterministic order with a continuation cursor when more matches exist

#### Scenario: Stable equal-time ordering
- **WHEN** cases share creation times and the reader follows a cursor
- **THEN** the identity tie-breaker prevents repeated rows and pages remain bounded

#### Scenario: No cases exist
- **WHEN** the organization has no cases or no cases match
- **THEN** the API returns an empty items array and no continuation cursor

### Requirement: Explicit business state and unknown values
Case projections SHALL preserve separate processing, freshness, current and last accepted outcomes under business-api-contracts. Input revision and concurrency version SHALL remain distinct. Amounts SHALL use exact decimal strings; missing supplier identity, unevaluated discrepancy and absent analysis SHALL remain explicit unknowns.

#### Scenario: Never analyzed
- **WHEN** a stored case has no accepted analysis
- **THEN** its outcome is pending and no successful checks, zero discrepancy or generated explanation is invented

#### Scenario: Changed evidence after clearance
- **WHEN** a previously cleared case has stale accepted analysis
- **THEN** its current outcome is null, its prior clearance remains historical and closure is prohibited

#### Scenario: Failed unchanged rerun
- **WHEN** an unchanged rerun fails after current accepted clearance
- **THEN** processing is failed while current freshness and clearance remain represented

### Requirement: Traceable case detail
Detail reads SHALL expose current invoice header and line values, classifications, pack identity, revisions, source references and accepted-analysis checks with their execution/result semantics. Historical or in-flight runs SHALL NOT masquerade as current accepted analysis. Collections within detail SHALL be bounded with independently traversable continuation links.

#### Scenario: Large case
- **WHEN** invoice lines, checks or evidence exceed the first detail page
- **THEN** continuation reads reconstruct each collection without silent truncation or unbounded responses

#### Scenario: Check could not execute
- **WHEN** an accepted check has processing_failed execution
- **THEN** its result remains null rather than being presented as a completed business discrepancy

### Requirement: Evidence access remains independently guarded
Case source links SHALL identify scoped documents, source records and locations and reuse authorized content/provenance access. A case link SHALL NOT confer content authority or bypass current security, integrity or provenance readiness checks.

#### Scenario: Evidence becomes unavailable
- **WHEN** a reader follows a case source link after its validation authority is fenced
- **THEN** original-content access fails safely under the evidence service policy while retained case identity remains inspectable

### Requirement: Ordered bounded case history
Case history SHALL expose attributable persisted case events in deterministic timestamp/identity order with bounded continuation. Intake history SHALL remain distinguishable from case events. Missing historical actor or analysis data SHALL remain unknown.

#### Scenario: Equal-time events
- **WHEN** multiple case events share a timestamp
- **THEN** pagination retains a stable identity order and preserves every event

### Requirement: Inspection has no business side effects
Case GETs SHALL NOT create cases, revisions, evidence links, analysis requests, decisions or case events. Normalization and finalization SHALL remain pre-case operations. Initial case/revision production SHALL be reserved for the explicit Start analysis lifecycle owned by story 038.

#### Scenario: Finalized invoice without a case
- **WHEN** a reader lists cases after invoice finalization but before Start analysis creates cases
- **THEN** no case is synthesized and no business rows are written

### Requirement: Versioned contracts and safe availability
Case endpoints SHALL publish additive versioned response/error contracts with bounded schemas and executable examples. Database or required capability unavailability SHALL return a safe unavailable response rather than an empty success or partial misleading detail. Existing database-free diagnostics SHALL remain usable.

#### Scenario: Database unavailable
- **WHEN** case persistence cannot be reached
- **THEN** the API returns service unavailable without database internals and does not claim that the organization has no cases

### Requirement: Honest PDF extraction inspection
Authorized existing case inspection SHALL distinguish queued/running extraction, completed interpretation with field blockers, processing failure and accepted reconciliation. Unknown PDF fields SHALL remain unknown until guarded acceptance. Bounded metadata SHALL identify actual provider/model/parser/prompt versions and available usage without credentials, paths or raw provider responses.

#### Scenario: Pending PDF case
- **WHEN** a reader opens a PDF case after Start analysis but before extraction acceptance
- **THEN** inspection shows stable case/line identity, pending processing and unknown business fields without invented amounts, supplier names or successful checks

#### Scenario: Missing field or provider outage
- **WHEN** extraction completes with a missing required field or fails due to provider unavailability
- **THEN** existing inspection shows the distinct blocker or processing failure with no false completion or clearance

### Requirement: PDF values retain exact provenance
Accepted PDF values SHALL expose exact original text, independently validated page/region references and scoped original-document links through existing inspection. Effective corrections SHALL remain distinguishable from original extraction. Extraction results SHALL NOT bypass current evidence authorization or replace newer case state.

#### Scenario: Inspect extracted invoice amount
- **WHEN** an authorized reader follows an accepted PDF amount citation
- **THEN** its text and page/location resolve to the immutable authorized source without falsely attributing corrected text to the PDF

#### Scenario: Revoked evidence access
- **WHEN** retained extraction is inspected after source access is revoked
- **THEN** case history remains safely inspectable under current case authority while original-content access is independently denied
