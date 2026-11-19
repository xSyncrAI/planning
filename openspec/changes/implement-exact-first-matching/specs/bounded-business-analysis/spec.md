# Spec Delta

## ADDED Requirements

### Requirement: Verified matching snapshot
Matching SHALL consume a closed, versioned immutable snapshot bound to organization, case, request, input revision and context version. It SHALL verify extraction fields and source references against supplied evidence before using them. Local snapshots SHALL confer no production authorization. Evaluation labels and expected candidate sets SHALL be rejected as runtime inputs.

#### Scenario: Tampered extraction value
- **WHEN** a supplied extraction result changes a value or citation relative to its verified evidence and correction lineage
- **THEN** matching rejects completion rather than treating the value as authoritative

#### Scenario: Foreign or stale context
- **WHEN** extraction, context or a supplied confirmation belongs to another organization, case or revision
- **THEN** input validation rejects the request without provider dispatch

### Requirement: Exact reference identity resolution
Matching SHALL compare valid supplier IDs, PO numbers and item codes exactly and case-sensitively without trimming or fuzzy normalization. Confirmed links SHALL require unique usable reference evidence or a valid supplied reviewer confirmation. Raw source references and their findings SHALL remain distinct from resolved links and application record identities.

#### Scenario: Exact supplier and order
- **WHEN** a valid supplier ID resolves uniquely and the referenced PO belongs to that supplier
- **THEN** matching emits confirmed supplier and PO links with source and reference evidence

#### Scenario: Similar identifier
- **WHEN** a source supplier ID differs from a master ID only by case or contains malformed whitespace
- **THEN** matching does not silently normalize it into a confirmed link and retains a review blocker

#### Scenario: Wrong supplier on PO
- **WHEN** an invoice references a PO belonging to another confirmed supplier
- **THEN** the PO link remains unresolved and the relationship mismatch is preserved

### Requirement: Reference key and relationship conflicts
Matching SHALL group supplier, PO-line and receipt-line records by their scoped logical keys, count identical repeated rows once, and retain all contributing provenance. Conflicting rows SHALL remain visible and unusable for affected links. PO supplier and receipt supplier, PO-line, item and unit relationships SHALL be validated before reference use.

#### Scenario: Repeated receipt
- **WHEN** two identical receipt rows share a receipt ID and receipt-line ID
- **THEN** one logical receipt association retains both source references without duplicating quantity participation

#### Scenario: Conflicting reference key
- **WHEN** two receipt rows with the same logical key disagree on quantity or target PO line
- **THEN** both survive with a reference-key conflict and affected receipt completeness is false

#### Scenario: Inconsistent receipt relationship
- **WHEN** a receipt names a PO line but its supplier, item or unit disagrees
- **THEN** it is excluded from usable receipt associations and the affected scope retains an explicit relationship conflict

### Requirement: Exact PO-line matching
Matching SHALL validate a supplied PO-line reference against the confirmed PO and item evidence. An absent line number SHALL resolve automatically only to one usable exact item match within a confirmed PO using verified identity evidence. Unit compatibility SHALL NOT determine identity. Missing, conflicting or mismatched identity evidence SHALL retain unresolved links and review blockers.

#### Scenario: Unique structured item
- **WHEN** the PO is confirmed, the line number is absent and a fixture-canonical structured item matches exactly one usable PO line
- **THEN** matching confirms that PO-line link with its deterministic evidence basis

#### Scenario: Printed line and item disagree
- **WHEN** a printed PO-line number resolves but the invoice item conflicts with that line
- **THEN** matching preserves the item mismatch and does not silently relink to another line

#### Scenario: Unit mismatch on an exact line
- **WHEN** supplier, PO, line number and item identify one line but the invoice unit differs
- **THEN** the identity link remains confirmed and unit compatibility remains a downstream reconciliation concern

### Requirement: Conservative matching candidate completeness
Matching SHALL derive authoritative candidates only from a complete declared reference snapshot and verified identity fields under fixture-v0.1 section 12.5. AI confidence, names, addresses and unverified extracted item codes SHALL NOT narrow candidates. Output SHALL distinguish trustworthy empty sets from unknown sets and identify candidate uncertainty scope for downstream checks.

#### Scenario: PDF item without confirmed line
- **WHEN** supplier is confirmed but a PDF-extracted item has no exact confirmed PO-line link
- **THEN** the item does not narrow the authoritative supplier-scoped candidate set

#### Scenario: Unknown supplier
- **WHEN** supplier identity is unresolved
- **THEN** output records batch-wide uncertainty rather than a trustworthy empty candidate set

#### Scenario: Trustworthy empty set
- **WHEN** a complete snapshot and verified supplier and structured item yield no eligible PO lines
- **THEN** the empty set is explicitly trustworthy while the unmatched invoice remains review-required

#### Scenario: Incomplete reference context
- **WHEN** the supplied reference snapshot does not declare complete relevant PO coverage
- **THEN** matching does not claim candidate completeness or absence of potential demand

### Requirement: Reviewer confirmation lineage
Matching SHALL consume supplied confirmations only when bound to the current organization, case, field or line target, revisions, authority reference and cited reference evidence. It SHALL preserve reviewer identity and confirmation provenance separately from extraction. Invalid, stale, conflicting or structurally unusable targets SHALL NOT become confirmed links. Matching SHALL NOT create reviewer decisions.

#### Scenario: Corroborated ambiguous supplier
- **WHEN** a current supplied reviewer confirmation selects a usable supplier with master-address corroboration and valid authority lineage
- **THEN** matching records a reviewer-confirmed supplier link and preserves the cited basis without claiming automatic identity inference

#### Scenario: Conflicting confirmations
- **WHEN** two supplied confirmations select different targets for the same relation and revision
- **THEN** validation rejects the contradictory confirmation set without silently choosing one

### Requirement: Bounded nonauthoritative match suggestions
Matching SHALL support an optional stage-scoped suggestion operation using only supplied candidates and necessary evidence. Suggestions SHALL be schema and reference validated, remain unconfirmed and leave deterministic candidates unchanged. Invalid suggestions and exhausted transient failures SHALL preserve deterministic results with warnings. Exact-only execution SHALL require no provider calls.

#### Scenario: High confidence suggestion
- **WHEN** an adapter suggests one ambiguous candidate with high confidence
- **THEN** the candidate remains unconfirmed, the authoritative set remains unchanged and dependent review blockers survive

#### Scenario: Invented target or confirmation flag
- **WHEN** suggestion output invents a target or evidence reference, or attempts to assert confirmation
- **THEN** the suggestion is rejected without repair and deterministic matching remains available

#### Scenario: Optional suggestion timeout
- **WHEN** a suggestion times out and its permitted transient retry also fails while execution time remains
- **THEN** matching completes with unresolved identity and a sanitized warning under the existing provider budget

### Requirement: Standalone matching verification boundary
A bounded standalone command SHALL emit one validated matching result or a sanitized nonzero failure without application writes. Output SHALL retain links, evidence, conflicts, candidates, blockers and execution metadata with false production eligibility. Existing diagnostic, skeleton and extraction invocations SHALL remain compatible. Offline verification SHALL require no credentials, live provider or evaluation labels.

#### Scenario: Credential-free walkthrough
- **WHEN** the documented exact-match example runs without services or model configuration
- **THEN** it emits a correlated result with confirmed exact links, receipt associations and zero provider attempts while production eligibility stays false

#### Scenario: Oversized or invalid request
- **WHEN** input exceeds declared resource bounds or fails schema or final lineage validation
- **THEN** the command exits nonzero without completed stdout, evidence leakage or uncontrolled background work
