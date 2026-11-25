# Spec Delta

## ADDED Requirements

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
