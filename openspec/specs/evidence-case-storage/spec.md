# evidence-case-storage Specification

## Purpose

Define the persistent evidence-to-case boundary so malformed, conflicting and unsupported inputs remain inspectable while typed business interpretations, provenance and scoped reviewer decisions remain auditable.

## Requirements

### Requirement: Occurrence identity and retries
The storage contract SHALL distinguish ingestion occurrence, document, source record, business identifier and content hash. A retry with the same scoped idempotency key and payload SHALL reuse the occurrence; a different payload SHALL conflict. Distinct ingestions SHALL remain distinct even when file bytes match.

#### Scenario: Identical invoice PDFs submitted separately
- **WHEN** two distinct ingestions contain byte-identical invoices
- **THEN** they retain separate document and source-record identities and remain available for duplicate detection

### Requirement: Raw evidence separate from interpretations
Raw source rows and values SHALL be preserved separately from typed invoice, supplier, PO-line and receipt-line interpretations. Conflicting rows and repeated source line numbers SHALL survive as reviewable findings. Missing values SHALL remain unknown, and unsupported values SHALL remain distinguishable from malformed values.

#### Scenario: Conflicting receipt quantity
- **WHEN** two source rows share a receipt key but report 30 and 35
- **THEN** both rows and their locations remain inspectable and neither quantity is silently selected for coverage

#### Scenario: Repeated invoice line number
- **WHEN** an invoice record contains two rows numbered 1
- **THEN** both raw rows remain available, a structural issue is recorded, and they are not silently summed or split into two invoices

### Requirement: Exact decimal values
Usable decimal values SHALL retain exact quantities at at most 3 meaningful decimal places, prices at 4 and stated money at 2, with documented finite ranges. Excess precision SHALL NOT be rounded into validity. Malformed or out-of-range inputs SHALL retain raw evidence and a classification rather than causing silent truncation or loss of the record.

#### Scenario: Meaningful excess precision
- **WHEN** quantity input is 40.0001
- **THEN** its raw text is retained, its usable quantity is unknown, and no write turns it into 40.000

#### Scenario: Trailing zeros and missing tax
- **WHEN** quantity is 40.0000 and tax is absent
- **THEN** quantity is valid as 40 and tax stays unknown rather than defaulting to zero

### Requirement: Source identity and typed relationships
Source identifiers SHALL remain separate from application UUIDs and compare exactly within a documented namespace. Logical supplier, PO-line and receipt-line keys SHALL support conflict review. Source-provided references SHALL remain separate from confirmed relationship identities, and invoice and PO lines SHALL retain item codes.

#### Scenario: Suspected duplicate invoice
- **WHEN** two source invoice records share confirmed supplier and invoice number
- **THEN** both cases can be stored without a business-key uniqueness failure

#### Scenario: Source supplier reference unconfirmed
- **WHEN** a source supplies a supplier identifier with multiple conflicting interpretations
- **THEN** the original reference is preserved without an automatically confirmed supplier link

### Requirement: Versioned provenance
Material fields and conclusions SHALL retain source identity, location, cited raw text, method, uncertainty where relevant, and revision or analysis context. Cited normalized text SHALL be stored separately. CSV record/column, PDF page and EML header or canonical-body offsets SHALL be representable; PDF boxes SHALL be optional.

#### Scenario: Reviewer corrects PO reference
- **WHEN** a reviewer changes an extracted PO reference using a document citation
- **THEN** old and new values, reviewer identity, evidence location and new revision remain inspectable

### Requirement: Stable issues and scoped resolutions
Issue identity SHALL remain stable across reruns for an unchanged semantic scope. Per-run detection observations SHALL remain separate from reviewer disposition. New candidates or materially changed evidence SHALL require renewed review; temporary uncertainty SHALL block applicability without deleting the historical resolution.

#### Scenario: Duplicate uncertainty clears
- **WHEN** uncertainty temporarily blocks an existing duplicate resolution and later clears with the same candidate scope
- **THEN** the original resolution can apply again without rewriting detection history or inventing a new decision

### Requirement: Atomic auditable decisions
Decisions SHALL preserve actor, authority basis, rationale, evidence, issue scope, expected case version and idempotency identity. Decision effects, case state/version and history SHALL commit atomically. Input and unsupported issues SHALL NOT be closed by business-exception resolution, and rejection SHALL preserve evidence.

#### Scenario: Resolve only price
- **WHEN** a reviewer resolves a price issue on a case with a quantity issue
- **THEN** only the price scope is resolved and the quantity issue remains open

#### Scenario: Stale or changed retry
- **WHEN** a new action uses a stale version or reuses an idempotency key with a different payload
- **THEN** it is rejected without partially committing a decision, case update or event

### Requirement: Safe evidence lifecycle
Document metadata SHALL distinguish staged, quarantined, validated, failed and finalized states, with generated storage keys and cleanup information. Database finalization SHALL NOT claim atomicity with filesystem writes, and unsafe or revoked intake SHALL NOT become usable evidence.

#### Scenario: Interrupted file write
- **WHEN** a file write fails before finalization
- **THEN** intake remains visibly incomplete and cleanup can identify abandoned storage without creating a usable document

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

### Requirement: Owner decision command authority
The application SHALL expose organization/case-scoped resolve, reject and request_more commands only to currently authorized owners. Commands SHALL require authenticated mutation protection and derive actor and role from server authority. Reviewer, viewer, client-upload and workflow credentials SHALL NOT confer decision authority.

#### Scenario: Reviewer write permission is insufficient
- **WHEN** an active reviewer submits a decision despite holding general organization write permission
- **THEN** the action is forbidden and no decision, version or event is published

#### Scenario: Foreign case or revoked owner
- **WHEN** an owner targets another organization's case or their membership/session has been revoked
- **THEN** existing scoped non-disclosure and authorization errors apply without mutation

### Requirement: Version-bound durable decision receipts
Commands SHALL contain kind, nonblank rationale and authority basis, expected case version, idempotency key and explicit scope/evidence identifiers. Exact authorized retries SHALL return the original immutable receipt even after case advancement. Changed payloads SHALL conflict; new stale commands SHALL fail without mutation. Receipts SHALL distinguish committed state from current case state.

#### Scenario: Lost response and later correction
- **WHEN** an authorized owner retries an identical committed command after a later case change
- **THEN** the original decision receipt is returned without a second event or version increment and without presenting its state as current

#### Scenario: Concurrent decisions and changed retry
- **WHEN** two distinct keys use the same expected version, or a committed key is reused with changed rationale or scope
- **THEN** at most one version-bound action commits and the competing action receives version_conflict or idempotency_conflict respectively

### Requirement: Explicit current issue resolution
Resolve SHALL select one or more distinct business issue observations belonging to the target case's current accepted analysis. Selected uncertain, input, unsupported, processing or foreign observations SHALL be refused. Each resolution SHALL retain its evidence and authority basis without rewriting check observations. Unselected blockers SHALL remain effective.

#### Scenario: Price resolved while quantity remains
- **WHEN** an owner resolves only a current price discrepancy with a valid basis on a case that also has a quantity discrepancy
- **THEN** the price resolution is recorded and the case remains awaiting_review because the quantity issue is unresolved

#### Scenario: Mixed valid and invalid scope
- **WHEN** a resolve command includes a valid business observation and a missing-input, stale or foreign observation
- **THEN** the entire command fails with no partially applied resolution

### Requirement: Complete current human closure
Human resolution SHALL require current accepted analysis and complete required checks with no unresolved input, unsupported, processing, uncertainty or business blockers after applicable scoped resolutions. Only then SHALL the case become human_resolved, distinct from auto_cleared. Materially stale analysis SHALL prevent fresh resolve commands; decisions SHALL NOT authorize payment or reserve receipt quantities.

#### Scenario: Missing evidence or stale analysis
- **WHEN** closure is attempted with missing required PO evidence, an unevaluated required check or stale accepted inputs
- **THEN** closure is refused and no passing check or human_resolved outcome is fabricated

#### Scenario: Last business discrepancy resolved
- **WHEN** the last eligible business issue is resolved and all other required analysis gates are satisfied
- **THEN** the case becomes human_resolved with its current accepted analysis and original discrepancies retained

### Requirement: Rejection and local information requests
Reject SHALL record a case-wide final rejection while preserving evidence, checks and earlier decisions. Request_more SHALL record a case-wide or explicitly targeted issue request and keep an awaiting-review case open, without sending messages or granting resolution effects. Both SHALL require current case version; stale analysis alone SHALL NOT prevent either action. Fresh decisions on rejected cases SHALL be refused.

#### Scenario: Information requested for missing input
- **WHEN** an owner records request_more against a missing-input issue on an awaiting-review case
- **THEN** the rationale, actor and requested scope are inspectable, the case stays open and no email is sent

#### Scenario: Reject with stale analysis
- **WHEN** an owner rejects a stale case using its current case version
- **THEN** rejection becomes authoritative and originals and prior results remain inspectable

### Requirement: Decision publication and result ordering
Decision identity, scope/evidence references, immutable receipt, case outcome/version and history SHALL publish in one transaction under current authority. Failed publication SHALL expose none of them. Concurrent corrections and result acceptance SHALL serialize with decisions, and an older result SHALL NOT overwrite a committed decision or reopen a rejected case.

#### Scenario: Failure before history publication
- **WHEN** a failure occurs after decision insertion but before the transaction commits its history and receipt
- **THEN** every decision effect rolls back and a subsequent valid attempt can commit once

#### Scenario: Result arrives after decision
- **WHEN** a result based on a pre-decision case version arrives after an owner decision
- **THEN** it remains historical without replacing the decision's effective outcome

### Requirement: Semantic resolution applicability
Applicable resolutions SHALL compare versioned semantic scope, relevant evidence/values, rule context and candidate membership independently of run-local identifiers. Changed material scope SHALL require renewed review. Temporary uncertainty SHALL suspend applicability without deleting the decision; the same certain semantic scope SHALL allow its resolution to apply again.

#### Scenario: Unchanged rerun uses new identifiers
- **WHEN** an unchanged case is analyzed again with new run/check identifiers but identical material scope
- **THEN** the prior resolution remains applicable without a new reviewer decision or changed detection history

#### Scenario: Candidates change or become uncertain
- **WHEN** a duplicate candidate set materially changes or temporarily becomes uncertain
- **THEN** historical decisions remain visible and cannot close the changed or uncertain scope; a restored identical certain scope can reuse its prior resolution

### Requirement: Independent duplicate and shared-scope decisions
A case decision SHALL affect only its selected case and issues. Duplicate retention resolution SHALL require current evidence of rejection authority for all competing erroneous records in that scope. Rejecting a peer SHALL NOT silently resolve the retained case, alter frozen analysis or clear shared quantity findings. Changed batch context SHALL require fresh analysis before closure.

#### Scenario: Retain one of two suspected duplicates
- **WHEN** an owner attempts to retain a duplicate while another current candidate is unrejected
- **THEN** resolution is refused; after peer rejection the retained case still needs fresh applicable analysis and an explicit decision

#### Scenario: Shared quantity discrepancy
- **WHEN** an owner resolves a quantity issue projected onto one participating case
- **THEN** other cases' projections and outcomes remain unchanged and no receipt quantity is reserved

### Requirement: Bounded decision inspection and eligibility
Authorized readers SHALL be able to inspect bounded decision receipts, actor identifiers, rationale, authority basis, selected issue/observation identities, evidence references and commit state. Owner decision context SHALL expose current case version, analysis identity/freshness and bounded eligible or blocked scopes. Context SHALL be advisory and SHALL be revalidated at commit; inspection SHALL NOT disclose private storage or credentials.

#### Scenario: Context changes before submit
- **WHEN** an owner reads eligible scopes and a correction or result changes the case before submission
- **THEN** the earlier context grants no authority and the outdated command fails its version/scope checks

#### Scenario: Restart and read history
- **WHEN** an authorized reader inspects a committed decision after service restart
- **THEN** its original receipt and scope/evidence lineage remain available with bounded pagination and the current case is obtained separately
