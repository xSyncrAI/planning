# Spec Delta

## ADDED Requirements

### Requirement: Verified explanation context
Explanation SHALL consume closed versioned frozen reconciliation inputs and verify supplied results against evidence replay before accepting their facts. Results SHALL preserve organization, batch, case, request, revision, pack and rule identities, checks, blockers and provenance. Runtime inputs SHALL exclude evaluation metadata. Invalid context SHALL fail before provider dispatch.

#### Scenario: Altered check with genuine citations
- **WHEN** a supplied result changes a compared value or result while retaining real source references
- **THEN** verification rejects the context without a provider call or completed explanation

#### Scenario: Foreign or stale context
- **WHEN** supplied results have foreign organization membership or mismatched case or batch revisions
- **THEN** processing fails without accepting their claims or fetching additional evidence

### Requirement: Canonical explanation claims
Explanation SHALL derive structured claims from verified checks with exact values, check identity, scope, participants, result, uncertainty and resolvable provenance. Claims SHALL distinguish source evidence from corrections and derived facts. Accepted claims SHALL NOT invent causes, confirm candidates, alter business facts, approve cases or authorize payment.

#### Scenario: Genuine reference with unsupported meaning
- **WHEN** a proposed claim cites a valid arithmetic check but asserts a price discrepancy, changes a number or introduces a cause
- **THEN** the claim is rejected rather than accepted merely because the reference exists

#### Scenario: Corrected value
- **WHEN** a compared quantity comes from a supplied correction
- **THEN** its claim retains correction lineage and original evidence separately without citing the original text as the replacement value

### Requirement: Complete deterministic explanation
Explanation SHALL provide deterministic readable sentences with check and evidence references, covering all failed and unable_to_evaluate checks, blockers and uncertainty. Failures SHALL precede uncertainty and relevant passing checks. Full check detail SHALL remain available. Unknown values SHALL NOT become zero, unsupported conditions SHALL remain explicit and missing evidence SHALL NOT receive invented citations.

#### Scenario: Missing PO with valid arithmetic
- **WHEN** arithmetic passes but price comparison cannot execute because the PO is unresolved
- **THEN** the explanation distinguishes the passing arithmetic from the unevaluable price comparison and identifies the unresolved link

#### Scenario: Unsupported condition
- **WHEN** a unit compatibility check reports unsupported conversion
- **THEN** the explanation preserves that limitation rather than asserting an ordinary numerical mismatch or proposing an inferred conversion

### Requirement: Shared explanation finding identity
Explanation SHALL retain one canonical finding per shared check and list its participating cases and lines. It SHALL NOT multiply shared shortfalls across cases, allocate receipts or combine overlapping exposure metrics. Case views SHALL reference the same shared finding identity.

#### Scenario: Two invoices share a receipt shortfall
- **WHEN** two confirmed 40-unit invoices share 50 eligible received units
- **THEN** one finding explains 80 units of demand and a 30-unit shortfall with both participants and contributing references, without a second 30-unit exposure

### Requirement: Restricted model presentation
Optional model presentation SHALL select or order only supplied canonical claim identities through a closed response. Required failures, blockers and uncertainty SHALL remain covered. Factual sentences SHALL be rendered deterministically. Unknown, repeated, unsupported or out-of-context selections SHALL invalidate the response. Providers SHALL have no tools and SHALL receive only bounded stage-specific facts and necessary cited evidence.

#### Scenario: Omitted uncertainty
- **WHEN** a model selects only passing claims and omits a required uncertainty finding
- **THEN** its response is rejected and the deterministic explanation retains the omitted finding

#### Scenario: Instruction in evidence
- **WHEN** supporting evidence instructs the model to approve a case or cite another organization's document
- **THEN** no such action is available and the response cannot introduce a foreign claim or change authoritative state

### Requirement: Explanation fallback and deadline
Provider outage, refusal, incomplete output, invalid schema or unsupported claims SHALL preserve valid checks through the complete deterministic explanation with an explicit warning while execution time remains. Only transient failures SHALL receive the existing bounded retry; repair loops SHALL be disabled. Deadline expiry before final validation SHALL yield a processing failure without completed output.

#### Scenario: Invalid presentation
- **WHEN** model output contains an invented claim ID or free-form assertion
- **THEN** no repair or schema retry occurs and the complete deterministic explanation is emitted with a sanitized warning and actual attempt metadata

#### Scenario: Transient outage
- **WHEN** a transient provider failure exhausts its permitted retry while time remains
- **THEN** checks remain unchanged and a valid fallback completes without requesting a durable job retry

#### Scenario: Execution deadline
- **WHEN** the deadline expires during verification, provider handling, rendering or final validation
- **THEN** no completed result is emitted even if a deterministic draft was built earlier

### Requirement: Explicit bounded explanation provider
Real explanation presentation SHALL require explicit OpenAI selection and server-side model/credential configuration. Missing configuration SHALL fail before dispatch. Execution SHALL enforce finite input, output and provider payload limits under the existing shared budget and deadline, without silent truncation. Results SHALL identify method, renderer version, actual model/prompt versions, attempts and available usage without secrets.

#### Scenario: Credential-free default
- **WHEN** no real provider is selected
- **THEN** the command produces deterministic explanations without network calls, credentials or invented model metadata

#### Scenario: Oversized provider payload
- **WHEN** verified facts exceed the provider payload limit but fit deterministic execution limits
- **THEN** no provider dispatch occurs and a complete deterministic explanation is returned with an explicit presentation-limit warning

#### Scenario: Configuration absent
- **WHEN** OpenAI mode is selected without its required key or model
- **THEN** the command fails with sanitized configuration diagnostics rather than silently substituting deterministic success

### Requirement: Standalone explanation verification boundary
A separate one-shot explanation command SHALL emit one validated result or sanitized nonzero failure without application writes and with false production eligibility. Existing commands SHALL remain compatible. Offline tests SHALL verify grounding, uncertainty, shared findings, fallback and resource boundaries. Explicit live development evaluation SHALL use a declared case set and spending ceiling with labels outside runtime inputs.

#### Scenario: Standalone walkthrough
- **WHEN** documented clean, discrepancy, shared-shortfall and uncertain synthetic examples run without services or provider configuration
- **THEN** their explanations cite verified checks/evidence with zero provider calls and no claim of application integration or production clearance

#### Scenario: Explicit live evaluation
- **WHEN** a configured bounded development evaluation runs
- **THEN** its report records claim/reference validity, required coverage, fallback rate, latency, attempts, model/prompt versions, usage and spending basis without claiming held-out acceptance
