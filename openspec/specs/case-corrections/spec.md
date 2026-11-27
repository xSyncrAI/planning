# case-corrections Specification

## Purpose

Provide validated owner corrections and explicit evidence relationships while preserving immutable evidence, attributable revision history and trustworthy analysis freshness.

## Requirements

### Requirement: Current owner correction authority
Correction commands SHALL require current owner membership, an authenticated session and valid CSRF authority. Authorization SHALL be enforced within the write transaction and before replay. Missing and foreign cases or evidence SHALL disclose no foreign metadata. Reviewer, viewer and client credentials SHALL NOT authorize corrections.

#### Scenario: Reviewer attempts correction
- **WHEN** a reviewer submits an otherwise valid correction
- **THEN** access is forbidden and no correction effects are persisted

#### Scenario: Authority revoked before replay
- **WHEN** an owner's membership is revoked before replay of a previously successful command
- **THEN** replay is denied without exposing the stored response

### Requirement: Bounded validated field replacements
Commands SHALL accept only published header fields and fields on existing stable line identities. Unknown fields, duplicate targets, malformed values and unsupported scale or range SHALL be rejected atomically. Missing values SHALL remain distinct from zero. Source evidence and reference-master records SHALL remain unchanged.

#### Scenario: Excess precision
- **WHEN** a command replaces quantity with 40.0001
- **THEN** validation fails without rounding or publishing any part of the command

#### Scenario: Existing line corrected
- **WHEN** an owner replaces a valid quantity on an existing line
- **THEN** the new revision retains its stable line identity and all unchanged fields and lines

#### Scenario: Unsupported structural edit
- **WHEN** a command attempts to add or delete a line or change a reference-master record
- **THEN** the command is rejected without changing evidence or case state

### Requirement: Explicit eligible evidence relationships
Owners SHALL change links only to eligible organization- and batch-scoped typed evidence, with rationale and verifiable citations. Source references SHALL remain distinct from confirmed identities. Ambiguous or contradictory relationships SHALL remain unresolved; changing a reference field alone SHALL NOT confirm a target. Link changes SHALL NOT grant evidence-content authority.

#### Scenario: Ambiguous purchase order
- **WHEN** corrected PO text still identifies conflicting eligible records
- **THEN** candidates remain inspectable and no automatic confirmation occurs

#### Scenario: Contradictory target
- **WHEN** a proposed PO-line confirmation conflicts with its selected PO or item relationship
- **THEN** confirmation is rejected without removing the conflict or partially changing links

#### Scenario: Unavailable evidence
- **WHEN** a proposed target is foreign, excluded, quarantined or lacks current validation authority
- **THEN** it cannot become usable linked evidence and no content authority is conferred

### Requirement: Immutable effective revision membership
Each published correction revision SHALL identify its complete effective link set and field interpretations. Prior revisions, candidates, original values and superseded links SHALL remain inspectable. Historical analysis SHALL retain its original relationships. Current reads SHALL distinguish effective membership from historical links without performing writes.

#### Scenario: Confirmed link replaced
- **WHEN** an owner replaces a confirmed link in a new revision
- **THEN** current reads use the new membership while the old revision and analysis retain the prior link

### Requirement: Attributable correction provenance
Each material field or link change SHALL preserve its correction identity, before/after values, actor, authority basis, rationale, evidence references and recording time. Reviewer replacements SHALL be identified as corrections rather than quoted as original document text. History and provenance SHALL be bounded and accessible only under current read authority.

#### Scenario: PO correction inspected
- **WHEN** an authorized reader inspects PO-1O45 corrected to PO-1045
- **THEN** both values, the owner, rationale, cited evidence and resulting revision are available without changing the original source

### Requirement: Atomic versioned correction publication
A material command SHALL atomically publish its revision, effective links, provenance, history, retry receipt and case transition. It SHALL increment input revision and concurrency version once using the expected case version. A competing stale command SHALL return version_conflict. Failed publication SHALL leave no partial effects.

#### Scenario: Competing owners
- **WHEN** two material commands use the same expected version
- **THEN** at most one commits and the other conflicts without partial changes

#### Scenario: Publication interrupted
- **WHEN** publication fails after inserting some correction records but before commit
- **THEN** all effects roll back and a valid retry can publish exactly one revision

### Requirement: Idempotent replay and no-op behavior
Commands SHALL require an idempotency key scoped to organization and case. Identical authorized retries SHALL return the original receipt before comparing the current version; changed commands under that key SHALL conflict. A new-key command SHALL still require the current version. A semantic no-op SHALL create no revision, case event or version change and SHALL return a replayable unchanged receipt.

#### Scenario: Successful response lost
- **WHEN** an identical command is retried after its first commit advanced the version
- **THEN** the original receipt is returned without another revision or event

#### Scenario: Unchanged replacement
- **WHEN** a current-version command supplies values and link state equal to the effective revision
- **THEN** it returns unchanged without invalidating analysis or advancing versions

### Requirement: Immediate analysis invalidation
A material correction SHALL advance batch context generation and mark accepted analysis stale on all non-rejected batch cases, preserving results and historical outcomes and prohibiting closure using them. A never-analyzed case SHALL remain pending. Corrections SHALL NOT dispatch analysis, import results, resolve business issues or claim clearance. Rejected cases SHALL reject new correction commands.

#### Scenario: Cleared case corrected
- **WHEN** a previously auto-cleared case receives a material correction
- **THEN** current outcome becomes null, prior clearance remains historical and closure is prohibited

#### Scenario: Pending case corrected
- **WHEN** a case without accepted analysis is corrected
- **THEN** it remains pending without fabricated analysis or a new run

#### Scenario: Rejected case edited
- **WHEN** a new correction command targets a rejected case
- **THEN** it is rejected without reopening the case or changing its authoritative rejection

### Requirement: Versioned contracts and safe failure
Correction and bounded history APIs SHALL publish additive versioned schemas, field limits and executable success/error examples. Errors SHALL expose stable codes and safe field paths without raw evidence, credentials or storage paths. Required persistence unavailability SHALL return safe unavailability and SHALL NOT claim a successful correction.

#### Scenario: Persistence unavailable
- **WHEN** required correction persistence is unavailable
- **THEN** the API returns dependency_unavailable without a false success receipt

### Requirement: Atomic batch context invalidation
Material corrections SHALL advance shared context generation once, increment peer concurrency versions without changing peer inputs, and retain attributable invalidation history. Rejected peers SHALL remain unchanged. No-op, replay and failed commands SHALL NOT advance generation or invalidate peers. Batch context and all correction effects SHALL commit or roll back together.

#### Scenario: Shared quantity becomes stale
- **WHEN** an owner changes quantity on one of two cases in a batch
- **THEN** both cases with accepted analysis become stale, only the edited input revision advances and no rerun is dispatched

#### Scenario: Rejected peer retained
- **WHEN** a material correction invalidates its batch
- **THEN** rejected peer state and version remain unchanged and never-analyzed peers stay pending

### Requirement: Bounded owner link target discovery
Current owners SHALL discover typed supplier, PO, PO-line, receipt and email targets from eligible evidence already included in the case's finalized batch. Reads SHALL bind organization, case version, revision, batch context, relation, optional stable line and search. Pages SHALL be bounded with deterministic continuation and safe identifying values. Reads SHALL create no relationships or source-content authority.

#### Scenario: Another organization's target
- **WHEN** a discovery request or cursor refers to a foreign organization, case or target
- **THEN** it is denied without foreign metadata and cannot be rebound to another collection

#### Scenario: Later upload or unsafe document
- **WHEN** evidence is outside finalized included membership, excluded, quarantined or currently unusable
- **THEN** it is not offered as an eligible target and discovery grants no bypass of validation or content retrieval policy

### Requirement: Proven relationship choices and citations
Discovery SHALL distinguish target identity from source references and provide server-derived ambiguity/compatibility or confirmation-block reasons plus bounded eligible citation choices. Confirmation eligibility SHALL follow the existing correction policy and remain advisory until commit. Citations SHALL identify the selected target's eligible source document and location without fabricating quoted text or accepting workflow advice as authority.

#### Scenario: PO-line without consistent parent
- **WHEN** a selected line target conflicts with the confirmed PO or item relationship
- **THEN** the choice cannot be presented as confirmed or confirmation-ready and the existing mutation still revalidates all constraints

#### Scenario: Citation and target mismatch
- **WHEN** a proposed citation cannot prove eligible evidence for the selected target
- **THEN** it is not offered as a valid choice and submission cannot derive authority from its mere presence in a different case view

### Requirement: Discovery drift and additive contracts
Target and citation continuations SHALL reject changed version/context, mismatched search/relation/line and invalid or duplicate parameters. Required dependency failure SHALL remain explicit unavailability. The API SHALL publish additive bounded schemas and executable success/error examples without weakening existing correction commands, role isolation or field-source relevance.

#### Scenario: Correction while selecting a target
- **WHEN** another command advances case or shared batch context before the next discovery page
- **THEN** continuation fails explicitly and the owner must refresh selection; no old page silently supplies current eligibility

#### Scenario: Historical target metadata
- **WHEN** a previously linked target is no longer usable under current validation authority
- **THEN** retained history can remain inspectable under its existing policy while fresh discovery and mutation refuse to treat it as newly eligible
