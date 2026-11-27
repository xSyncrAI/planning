## MODIFIED Requirements

### Requirement: Minimal read-only case destination
The case destination SHALL fetch current scoped detail and show invoice identity, supplier, PO, amount/currency, pack/version, input revision, concurrency version and explicit state. Missing accepted analysis SHALL remain explicit. Inspection SHALL remain available to authorized readers; corrections, reruns and decisions SHALL require their separately specified authority and flows. The destination SHALL NOT fabricate explanations or claim that this incremental slice completes the review workspace.

#### Scenario: Open pending case
- **WHEN** a reader opens a case with no accepted analysis
- **THEN** persisted header and pending state appear without generated findings or passing checks, and any owner decision action depends on fresh server eligibility

#### Scenario: Unknown or foreign case
- **WHEN** scoped detail returns not found
- **THEN** a generic unavailable-case message and safe queue return appear without disclosing a foreign case's identity

## ADDED Requirements

### Requirement: Owner decision eligibility and scope
The workspace SHALL offer decision preparation only to owners using fresh version-bound server context. It SHALL display eligible and blocked issue observations through bounded pages and distinguish whole-analysis blockers from loaded items. Resolve SHALL require explicit eligible selections; request-information SHALL support case-wide or explicit scope; rejection SHALL be case-wide. Client eligibility SHALL confer no authority.

#### Scenario: Partial resolution
- **WHEN** an owner selects only a price observation while a quantity issue remains
- **THEN** only that selected scope is submitted and the workspace does not promise case closure

#### Scenario: Stale or incomplete analysis
- **WHEN** context forbids resolve because analysis is stale, uncertain or blocked by required inputs
- **THEN** resolve is unavailable with an explanation, while reject and request-information follow their separate server eligibility

#### Scenario: Context pagination changes
- **WHEN** a later eligibility page conflicts with the original version or analysis identity
- **THEN** the selection is invalidated and fresh context is required before preparing another command

### Requirement: Explicit reviewed decision command
The workspace SHALL require rationale and authority basis within published API bounds and show kind, selected scope and consequences before explicit save. It SHALL distinguish human resolution from deterministic clearance, local information recording from messaging, and rejection from deletion. Duplicate retention SHALL obey server eligibility and require fresh analysis after peer rejection. Saving SHALL NOT dispatch analysis or authorize payment.

#### Scenario: Request information
- **WHEN** an owner confirms a valid local information request
- **THEN** the command is submitted once, no message or rerun is sent, and current waiting state comes from a fresh case read

#### Scenario: Duplicate retention blocked
- **WHEN** a competing candidate is unrejected or the retained case is stale after peer rejection
- **THEN** the workspace explains the server refusal without silently rejecting peers or resolving the retained case

### Requirement: Exact decision retry and safe authority lifecycle
An uncertain submission SHALL retain its original command and key for explicit identical retry with fresh mutation proof. It SHALL prevent a replacement command until the uncertainty is resolved or explicitly abandoned with notice that commit may have occurred. Scope changes and access loss SHALL clear private decision state and fence late responses. Reload SHALL never submit; loss of an in-memory retry SHALL be disclosed through receipt/history inspection guidance.

#### Scenario: Response lost after commit
- **WHEN** the first response is lost and the owner explicitly retries
- **THEN** the identical serialized command and key are sent with fresh proof even if the case version has since advanced

#### Scenario: Version conflict before commit
- **WHEN** a fresh command is rejected for stale version
- **THEN** the workspace requires fresh inspection and confirmation rather than silently rebasing the command

#### Scenario: Organization switch during save
- **WHEN** a response arrives after the active organization or verified owner scope changes
- **THEN** it cannot populate the new scope or trigger navigation

### Requirement: Decision receipt and current state inspection
Authorized readers SHALL inspect bounded decision receipts with actor, kind, scope, rationale, authority basis, evidence references and recorded commit state. Legacy unavailable receipts SHALL remain explicit. A validated receipt SHALL confirm only the recorded command; the workspace SHALL refresh current case state separately. Failed refresh SHALL preserve receipt success without presenting committed state as current. Historical decisions SHALL NOT imply current applicability.

#### Scenario: Receipt succeeds but refresh fails
- **WHEN** a validated decision receipt is received but current detail is unavailable
- **THEN** the saved receipt remains visible, current state is unavailable and no next-case navigation occurs until recovery

#### Scenario: Legacy decision
- **WHEN** the API reports receipt unavailability for an older decision
- **THEN** the workspace labels that limitation and permits authorized rationale inspection without inventing commit details

### Requirement: Queue-aware Save and next
Save & next SHALL navigate only after a validated decision receipt and fresh case read. It SHALL discover the next other awaiting-review case through server-ordered queries preserving queue filters and page size, skipping waiting and other nonactionable states. Changed membership SHALL restart discovery without stale cursors. Exhaustion SHALL return to the filtered queue; errors or bounded-search pauses SHALL remain distinct from exhaustion and SHALL NOT repeat the decision.

#### Scenario: Decision removes current row from filter
- **WHEN** saving changes the case so it leaves the initiating queue cohort
- **THEN** discovery restarts from the first page with the same filters, skips the saved case and opens the first other actionable result

#### Scenario: No remaining actionable case
- **WHEN** server pagination is exhausted without another awaiting-review case
- **THEN** the filtered queue is shown with a saved-decision notice

#### Scenario: Search paused or unavailable
- **WHEN** discovery reaches its read bound or encounters an error
- **THEN** the receipt remains available with explicit continue, retry or return controls and no claim that the queue is exhausted

### Requirement: Accessible decision interaction
Decision preparation, review, receipt paging and post-save navigation SHALL be keyboard-operable at desktop and 390 pixels with visible focus and announced status/errors. Dialog dismissal SHALL restore a surviving trigger or safe section heading. Pending writes SHALL prevent duplicate dispatch without losing focus. Success and failure SHALL provide appropriate focus destinations while respecting user movement during asynchronous reads.

#### Scenario: Narrow keyboard decision
- **WHEN** an owner selects scopes, reviews, submits and inspects a receipt at 390 pixels using a keyboard
- **THEN** text and actions remain readable without page overflow, status is announced and focus remains usable through success or failure
