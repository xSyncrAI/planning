## ADDED Requirements

### Requirement: Browser revision and logical-run discovery
Authorized case readers SHALL discover bounded revision and logical-run pages and explicitly select an entry for inspection. Current input, active request, accepted result, freshness, execution state and result availability SHALL remain independent labels. Worker retries SHALL NOT appear as new runs. Existing activity/correction/decision history SHALL remain accessible.

#### Scenario: Failed unchanged rerun
- **WHEN** an earlier accepted result is current and a later unchanged run failed
- **THEN** the browser shows both facts without replacing current clearance with the failed execution or inventing another input revision

#### Scenario: Historical membership unknown
- **WHEN** a selected revision has unprovable legacy evidence membership
- **THEN** inspection labels membership unknown rather than borrowing current links or implying a verified empty set

### Requirement: Pinned historical browser inspection
Selected-run inputs, effective interpretations, findings, explanations, citations, participants and versions SHALL stay bound to that run. Historical values SHALL preserve exact decimal strings, nulls and source identities. Current result data, currency and source authority SHALL NOT be substituted. Unsupported, invalid and not-produced output SHALL retain explicit availability.

#### Scenario: Corrected PDF rerun
- **WHEN** a reader opens an earlier PDF run after a corrected new run is accepted
- **THEN** the browser distinguishes that run's submitted unknowns, extracted values and correction overlay from the current interpretation

#### Scenario: State changes while inspecting
- **WHEN** a page or exact-value fragment conflicts with the selected case/run binding
- **THEN** the view discards incompatible content and requires explicit selected-run refresh without switching to today's accepted result

### Requirement: Exact historical value reading
Historical previews SHALL identify truncation and offer explicit bounded exact-value reading. Fragments SHALL be reassembled under one validated resource binding before structured rendering. Partial JSON SHALL NOT be presented as complete evidence. Large values SHALL remain incrementally readable without unbounded automatic collection traversal or provider calls.

#### Scenario: Long Unicode value
- **WHEN** an exact structured value spans multiple code-point fragments
- **THEN** the reader can explicitly continue, completeness remains visible, and final rendering preserves original Unicode, nulls and decimal strings

### Requirement: Three-way decision applicability presentation
The browser SHALL distinguish immutable decision commit state, applicability recorded at a selected run's acceptance, and applicability to current accepted analysis. Unknown legacy proof and not-accepted runs SHALL remain explicit. Receipt access SHALL use current authority and SHALL NOT imply a new decision, a passing deterministic check or payment authorization.

#### Scenario: Later decision
- **WHEN** a decision is recorded after the selected run was accepted
- **THEN** current applicability may differ while recorded acceptance applicability and the original receipt remain unchanged

### Requirement: Published correction field coverage
Owners SHALL be able to prepare supported replacements for all published correction header/line fields on existing stable line identities, with exact before/raw replacement values, field-specific eligible citations and rationale. Review, explicit save, no-op receipts, exact retries and batch staleness SHALL retain existing semantics. Unknown values SHALL stay distinct from zero; no line creation/deletion or master editing SHALL be introduced.

#### Scenario: Correct a field outside the initial slice
- **WHEN** an owner corrects a supported invoice date or existing line item code with eligible original-source evidence
- **THEN** review and submission retain its precise target and rationale without changing original evidence, recalculating values or dispatching analysis

#### Scenario: No eligible field evidence
- **WHEN** the source lookup cannot supply a valid citation for the selected field
- **THEN** the UI explains the unavailable correction path and does not reuse another field's citation or invent a source value

### Requirement: Explicit browser evidence relationship commands
Owners SHALL inspect current candidate/confirmed/rejected relationships and prepare candidate, confirm, reject or remove commands for eligible same-batch targets. Relation, target, stable line when required, citations, rationale and current link identity when required SHALL be explicit in review. Candidate selection SHALL NOT imply confirmation. Readers without owner authority SHALL retain inspection only.

#### Scenario: Ambiguous purchase order
- **WHEN** multiple eligible interpretations share the referenced PO key
- **THEN** the UI exposes ambiguity and server-proven confirmation restrictions without choosing a target from model advice or field text alone

#### Scenario: Material link change
- **WHEN** a link correction returns a validated changed receipt
- **THEN** current views refresh, prior batch analyses remain stale and retained history stays inspectable; reruns and business decisions require separate actions

#### Scenario: Lost link-command response
- **WHEN** the write may have committed but a validated receipt was not received
- **THEN** the original version-bound body and idempotency key remain available for explicit identical retry with fresh proof, without automatic resubmission

### Requirement: Reading-intent focus recovery
Explicit page/block replacement and failure SHALL leave a usable reading or error focus destination when the focused element is removed. Surviving controls SHALL retain focus when the reader moved deliberately. Dialog return, historical refresh and relationship/correction feedback SHALL be keyboard accessible at desktop and 390px without page overflow.

#### Scenario: Focused reference removed by replacement
- **WHEN** the reader moves into a reference control that is removed by a pending block replacement
- **THEN** focus recovers to an appropriate surviving reading destination without overriding a deliberately selected surviving control

#### Scenario: Failed source or check pagination
- **WHEN** a requested page fails and its initiating control disappears
- **THEN** the safe warning receives an appropriate focus destination and offers explicit recovery without a mutation
