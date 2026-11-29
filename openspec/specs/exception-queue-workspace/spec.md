# exception-queue-workspace Specification

## Purpose

Provide authorized browser discovery of persistent invoice cases and read-only inspection with explicit states and a reliable return to the reader's queue context.

## Requirements

### Requirement: Server-backed case discovery
The queue SHALL search invoice, supplier and PO text and compose status, exception type, supplier identifier and batch filters through scoped API reads. Search SHALL preserve literal semantics and API bounds. Filter changes SHALL restart pagination. The queue SHALL preserve server order and SHALL NOT filter or sort only the loaded page as if it represented all cases.

#### Scenario: Combined search and filters
- **WHEN** a reader searches an invoice and selects status, exception type, supplier identifier and batch
- **THEN** the request composes those filters in the active organization and displays only the returned matching rows

#### Scenario: Search is superseded
- **WHEN** a reader changes the search or filter while an earlier request remains pending
- **THEN** the earlier result cannot replace the latest query's rows or errors

#### Scenario: Invalid search
- **WHEN** a search exceeds 200 Unicode characters or the URL contains invalid filter values
- **THEN** the reader receives accessible validation or safe URL recovery without repeatedly submitting an invalid API query

### Requirement: Bounded cursor navigation
The queue SHALL provide bounded server pages with Next, Previous, page-size selection and Refresh. Next SHALL depend on returned continuation availability; Previous SHALL use visited page context. Totals SHALL remain unknown unless explicitly supplied by an authoritative API. Refresh and changes to filters or page size SHALL restart from the newest first page.

#### Scenario: More matching cases
- **WHEN** the server returns a continuation for the current page
- **THEN** Next fetches that continuation without loading the entire collection or claiming an organization-wide total

#### Scenario: Live queue changes
- **WHEN** newer cases arrive while a reader navigates later pages
- **THEN** the UI retains live cursor semantics and Refresh starts again at the first page without promising a frozen snapshot

#### Scenario: Unavailable continuation
- **WHEN** a saved continuation is rejected as invalid or conflicting
- **THEN** the UI offers an explicit restart preserving filters and does not mislabel the failure as an empty queue

### Requirement: Explicit state and exact values
Rows SHALL distinguish queue status, processing and analysis freshness, including pending, awaiting information and stale analysis. Last accepted outcomes SHALL remain historical when stale. Monetary strings SHALL retain decimal precision and per-row currency; unknown supplier, amount, currency or price variance SHALL remain unknown. The UI SHALL NOT calculate reconciliation results or imply payment authorization.

#### Scenario: Stale clearance
- **WHEN** a case has stale accepted clearance and no current outcome
- **THEN** the queue labels it stale and the prior clearance is identified only as historical

#### Scenario: Failed unchanged rerun
- **WHEN** a case has failed processing but retains current accepted clearance
- **THEN** both facts are visible without turning the failed rerun into a business discrepancy

#### Scenario: Unknown exposure
- **WHEN** the server does not supply a price variance total or currency is missing
- **THEN** the UI communicates the unavailable total or unknown currency accessibly without substituting zero, USD or a derived loss

### Requirement: Context-preserving case opening
Opening a case SHALL preserve search, filters, page size and current page context for Back to queue and browser history. Return navigation SHALL restore the initiating row's focus and scroll when available. Reloaded queue URLs SHALL recover valid query context; direct case links without queue context SHALL offer a safe default queue return. Context SHALL NOT confer organization authority.

#### Scenario: Return to a filtered later page
- **WHEN** a reader opens a row on a filtered later page and returns through Back to queue or browser Back
- **THEN** the same query and page context are restored and focus returns to the initiating row if it remains present

#### Scenario: Refresh or direct link
- **WHEN** a reader reloads a queue URL or directly opens a case URL
- **THEN** valid query context is recovered for the queue, and the case remains session-gated with a usable internal return path

### Requirement: Minimal read-only case destination
Current scoped detail SHALL show invoice identity, supplier, PO, amount/currency and state. Recorded revisions and pack versions SHALL remain reachable through authorized history. Missing accepted analysis SHALL be explicit. Authorized readers SHALL retain inspection; corrections, reruns and decisions SHALL preserve their separate authority, server version binding and flows. The page SHALL NOT fabricate explanations or claim the workspace is complete.

#### Scenario: Open pending case
- **WHEN** a reader opens a case with no accepted analysis
- **THEN** persisted header and pending state appear without generated findings or passing checks, and any owner decision action depends on fresh server eligibility

#### Scenario: Unknown or foreign case
- **WHEN** scoped detail returns not found
- **THEN** a generic unavailable-case message and safe queue return appear without disclosing a foreign case's identity

### Requirement: Honest mock adaptation
The queue SHALL follow the refreshed mock's review layout, search, summary-card status filters and invoice amount and price variance columns using actual API data. Unavailable aggregate counts, metrics and suggested reviews SHALL be identified as unavailable. A row SHALL NOT invent an exception classification absent from its response. Populated sample business results SHALL NOT be embedded in runtime pages.

#### Scenario: No aggregate API
- **WHEN** the queue has one page of cases but no organization totals or aggregate endpoint
- **THEN** it shows the loaded-page size or unavailable aggregate copy without presenting that page as the whole organization or fetching every page to calculate totals

#### Scenario: Intake exists before case production
- **WHEN** finalized evidence exists but the server returns no cases
- **THEN** the queue explains that no cases exist yet without creating cases or claiming successful reconciliation

### Requirement: Safe read lifecycle and errors
Queue and case reads SHALL use current session and organization authority. Identity, organization or session changes SHALL clear private rows, detail and transient navigation state; late responses SHALL NOT restore them. Empty success SHALL remain distinct from loading, malformed data, network failure, denial and dependency outage. Retry SHALL be explicit and SHALL NOT perform business mutations.

#### Scenario: Organization switch during a read
- **WHEN** an earlier organization's response arrives after switching
- **THEN** it cannot populate the new organization's queue or detail, and old page cursors are discarded

#### Scenario: Session expiry or revoked access
- **WHEN** a case read returns 401 or 403
- **THEN** private case data is cleared and the established session handoff or access-denied state appears without automatic mutation replay

#### Scenario: Dependency failure
- **WHEN** the API returns 503 or invalid response data
- **THEN** the page shows safe retryable unavailability and a correlation reference when available instead of an empty success

### Requirement: Accessible responsive queue experience
Search, filters, pagination and row opening SHALL be keyboard-operable with accessible names, visible focus and announced loading/errors. Desktop and 390-pixel layouts SHALL remain usable without page-level overflow. Horizontal scrolling needed for the grid SHALL remain contained within its region. Header and return navigation SHALL retain understandable focus.

#### Scenario: Narrow-screen keyboard review
- **WHEN** a reader searches, pages, opens a case and returns at 390 pixels using a keyboard
- **THEN** controls and status are readable, focus is visible and the grid does not cause page-level horizontal overflow

### Requirement: Authoritative summary-card filters
The queue SHALL offer native button cards for Invoices in scope, Auto-cleared, Review required and Amount under review, using authorized organization or batch summaries. Invoices in scope SHALL select all cases; Auto-cleared SHALL select current cleared cases. Both review cards SHALL select awaiting_review plus awaiting_information and share pressed/selected state. Loading or failed aggregates SHALL remain explicitly unavailable.

#### Scenario: Review cohort
- **WHEN** either review card is activated
- **THEN** both review cards are pressed and the server-paginated table includes both review statuses, excluding other outcomes

#### Scenario: All cases versus completed processing
- **WHEN** the summary contains unfinished cases
- **THEN** Invoices in scope displays the all-case count with a separate count of completed processing, and selects all cases without claiming all completed

#### Scenario: Invoices needing reanalysis
- **WHEN** the authorized summary reports cases whose analysis is stale
- **THEN** the reanalysis count opens the server-filtered stale cases in the same organization or selected batch

#### Scenario: Exact invoice values
- **WHEN** review amounts contain multiple currencies or incomplete coverage
- **THEN** the card preserves exact per-currency strings and coverage, identifies invoice value rather than discrepancy, and does not invent zero or a combined currency total

#### Scenario: Independent read failure
- **WHEN** summary retrieval fails while rows succeed, or rows fail while summary succeeds
- **THEN** the failed section shows explicit unavailability and retry while independently successful content remains usable under current authority

### Requirement: Explicit card reset and scope
Card activation SHALL retain organization, optional batch and page size, clear search, supplier and exception filters, and restart pagination. The table heading SHALL identify the effective cohort and additional filters. Default queue entry SHALL select all cases. Existing single-status deep links SHALL remain usable without falsely selecting a combined-review card.

#### Scenario: Card from a narrowed later page
- **WHEN** a reader activates a card after searching and filtering by supplier/type on a later batch-scoped page
- **THEN** search, supplier/type and cursor history are cleared, the batch/page size remain, and cards describe that batch scope

#### Scenario: Search debounce and card activation
- **WHEN** a card is activated while an earlier search update is pending
- **THEN** the old search cannot reapply after the card reset

#### Scenario: Existing status link
- **WHEN** an Overview awaiting-information link opens the queue
- **THEN** only that status is queried, its effective filter is visible and neither combined-review card claims the subset is the complete review cohort

### Requirement: Safe row opening and return focus
Noninteractive row areas SHALL open the case once on ordinary click. A native supplier action SHALL provide keyboard case opening and replace the separate Open column. Selecting text, using embedded controls or modified clicks SHALL NOT cause duplicate or unintended row navigation. Return navigation SHALL preserve query, cursor history and scroll and restore the supplier action's focus when available.

#### Scenario: Keyboard round trip
- **WHEN** a reader activates the supplier action on a filtered later page and returns
- **THEN** the original context and supplier-action focus are restored without dependence on a removed Open column

#### Scenario: Text selection and controls
- **WHEN** a reader selects invoice text, clicks an embedded control or activates the supplier action
- **THEN** row handling does not interfere with selection or the control and supplier activation opens exactly once

### Requirement: Accessible review row presentation
Rows SHALL have alternating surfaces, pronounced mint hover and focus-within highlights and a teal leading edge. Review required badges SHALL be rounded amber with a visible 2.4-second halo/dot pulse. Awaiting information SHALL have a distinct static badge. Other states SHALL NOT pulse. Text/icons, visible focus and contrast SHALL convey meaning independently of color; reduced motion SHALL disable animation.

#### Scenario: Mixed states and reduced motion
- **WHEN** review, waiting, completed, stale and processing-pending cases are shown with reduced motion enabled
- **THEN** only review badges would otherwise pulse, all animation is disabled, and every state remains readable and distinguishable

#### Scenario: Narrow layout
- **WHEN** the queue is viewed at 390 pixels with long names, exact amounts and keyboard navigation
- **THEN** cards wrap readably, focus remains visible and grid overflow stays inside its region without page-level overflow

### Requirement: Readable accepted reconciliation checks
The read-only case page SHALL present accepted checks with readable sentence-case
English titles and source-specific comparison labels. It SHALL retain exact server
values, explicit uncertainty, current/historical distinction and payment boundaries.
Original accepted prose SHALL remain available through explicit technical expansion.

#### Scenario: Price mismatch
- **WHEN** the accepted check reports invoice price 105, PO price 100 and variance 200
- **THEN** the page displays those supplied values under readable distinct labels without recalculating them or displaying UUID prose in the primary summary

#### Scenario: Missing or historical value
- **WHEN** a comparison is unavailable or belongs to historical analysis
- **THEN** missing values do not become zero and current invoice currency is not assigned to historical comparisons

### Requirement: Attention-first bounded inspection
The page SHALL group nonpassing checks before collapsed passing checks in a stable
order within each loaded page. Locally derived counts and completion claims SHALL be page-scoped; separately supplied authoritative reported-check totals SHALL retain their API scope and coverage labels.
Duplicate candidates SHALL remain candidates and shared findings SHALL not imply
one independent shortfall per participating case.

#### Scenario: Later check pages
- **WHEN** the server supplies a continuation
- **THEN** the page identifies incomplete check coverage and offers bounded continuation without claiming that unseen checks passed

#### Scenario: Possible duplicate
- **WHEN** an accepted finding supplies duplicate candidate IDs
- **THEN** the UI offers scoped candidate navigation without treating either case as rejected

### Requirement: Read-only line and source inspection
The page SHALL expose bounded current invoice lines and explicit case-level citation
reads using existing scoped APIs. Loaded data SHALL match the current detail context.
Quoted values SHALL preserve source location, text and explicit excerpt limits, with
no invented per-check source relationship or authority bypass.

#### Scenario: Quoted CSV value
- **WHEN** a reader requests an authorized citation's value
- **THEN** the page shows its supplied row and column and exact text after revision checks, and identifies any truncated excerpt

#### Scenario: Revision or access changes
- **WHEN** source pagination or a quote read encounters version drift, denial or an expired session
- **THEN** old source material cannot be restored by a late response and the page displays safe failure or established session handoff

### Requirement: Preserve scope and usable source identity
The presentation SHALL distinguish PO-line aggregate quantities from one invoice's
line quantities, and PO order excess from receipt shortfall. Input validation SHALL
identify recognized required fields in the visible reading path without inventing
missing values. Source inspection SHALL retain document identity and original
reference paths while grouping repeated locations and supporting backward navigation.

#### Scenario: Shared demand across duplicate invoices
- **WHEN** the accepted PO-line demand is 60 and the current invoice quantity is 30
- **THEN** the check labels 60 as a total across the PO line and the invoice line remains 30

#### Scenario: Missing purchase order identifiers
- **WHEN** canonical accepted input validation identifies po_number or po_line_number
- **THEN** the visible title and summary distinguish the fields without opening Technical details

#### Scenario: Invoice and purchase order quote the same column
- **WHEN** two source documents cite unit_price on CSV row 2
- **THEN** the reader can distinguish their documents, inspect each original field path and quote, and return to an earlier source page

#### Scenario: Quantity display and narrow layout
- **WHEN** the case is inspected at a narrow width
- **THEN** quantity values do not inherit currency suffixes, line headers do not break within words, and table overflow stays within its container

### Requirement: Persisted read-only case activity
The case page SHALL offer explicit bounded inspection of persisted activity and
correction commands through existing authorized reads. It SHALL preserve API order,
recorded timestamps and actor uncertainty without fabricating names or complete totals.
Activity/correction inspection itself SHALL NOT submit correction, decision, rerun or payment actions; separately specified owner controls remain governed by their own authority and reviewed flows.

#### Scenario: Inspect activity
- **WHEN** an authorized reader selects Activity
- **THEN** only persisted events are shown in server order with recorded time and actor, and an empty success remains distinct from failure

#### Scenario: No-op correction
- **WHEN** the recorded correction receipt says no input changed
- **THEN** the entry identifies no input change rather than claiming a new revision or analysis

### Requirement: Exact historical correction inspection
Readers SHALL explicitly open a correction's supplied rationale and bounded operations.
Historical values SHALL preserve precision and missingness without inheriting current
currency, source membership, business outcome or relationship authority.

#### Scenario: Exact before and after
- **WHEN** a recorded decimal is longer than JavaScript safe numeric precision
- **THEN** before/after strings remain exact, null and empty values remain distinct, and no browser calculation or rounding occurs

#### Scenario: Historical evidence lineage
- **WHEN** a correction records citation and provenance identities
- **THEN** the original identities remain inspectable without being relabeled as current quotes or per-check source relationships

### Requirement: Scope-consistent history reads
Loaded history SHALL match the parent case context. Context-free correction resources
SHALL be bracketed by revision/result/version checks, and continuation URLs SHALL stay
within the selected case and command. Denial, drift or expiry SHALL clear loaded history.

#### Scenario: Case changes during a correction read
- **WHEN** the post-read context differs from the parent case detail
- **THEN** the correction is not displayed and the reader receives an explicit refresh path

#### Scenario: Late response after navigation
- **WHEN** an old case or organization request completes after its scope ends
- **THEN** it cannot restore old history, rationale or error state, nor end a replacement session

### Requirement: Accessible bounded historical navigation
History views and operation pages SHALL support keyboard navigation, honest page scope,
contained narrow-screen layouts, visible heading focus and explicit safe error recovery.
Completion SHALL preserve deliberate focus movement made while a request is pending.

#### Scenario: Navigate correction operations
- **WHEN** another operation page is available and the reader moves forward then backward
- **THEN** the recorded rationale remains associated with that command and the correct bounded operation pages return

#### Scenario: Error during inspection
- **WHEN** a historical read is denied or becomes inconsistent
- **THEN** loaded private history is cleared and a safe error heading and Refresh case control are available without replaying any mutation

### Requirement: Owner field correction from current case evidence
An owner SHALL review and explicitly save one supported field correction using direct source evidence, rationale, expected case version and fresh CSRF. Non-owners SHALL have no write controls. Exact raw text and explicit null SHALL reach server validation; the browser SHALL NOT recalculate amounts or confirm links. Full published header/line coverage SHALL include the initial six fields named in the cited-change scenario below.

#### Scenario: Review and save a cited field change
- **WHEN** an owner selects a current field, a direct source citation and a rationale
- **AND** published coverage includes the initial PO number, invoice total, line PO number, quantity, unit price and line amount fields
- **THEN** the UI shows a review step before any correction POST
- **AND** the picker and review show the cited value, and line citations are restricted to the selected source row
- **AND** it discloses batch-wide staleness and absence of automatic recalculation, rerun or business approval
- **AND** only explicit save sends the version-bound command with a fresh CSRF proof

#### Scenario: Uncertain correction response
- **WHEN** a dispatched correction has no validated success or definite rejection
- **THEN** the UI SHALL NOT claim success or create a replacement command silently
- **AND** an explicit retry reuses the identical original body/key with fresh proof
- **AND** no automatic retry is dispatched

#### Scenario: Case or authority changes
- **WHEN** read context, owner authority or mounted session/case scope changes
- **THEN** stale reads and writes SHALL NOT populate a new scope
- **AND** access/version failures require an explicit fresh case read

#### Scenario: Recorded success or no-op
- **WHEN** the response is a validated receipt for the requested case
- **THEN** the UI distinguishes a material correction from a no-op
- **AND** it requires a fresh case read before another edit, without claiming new analysis or clearance

#### Scenario: Reject an unrelated source
- **WHEN** a fresh field correction sends a citation from another invoice, another field, or another row for a line edit
- **THEN** the backend returns a validation error without recording a correction or advancing versions
- **AND** an invoice with no eligible cell has no selectable evidence for that field

### Requirement: Explicit owner case rerun

The case workspace SHALL allow an owner to confirm a single-invoice rerun for a
stale analysis or an execution failure when the case is eligible. It SHALL bind
the request to current case readiness and the displayed case version.

#### Scenario: Queue a fresh check after a correction
- **WHEN** an owner opens a stale case and confirms a ready rerun
- **THEN** the workspace submits one version-bound request for the displayed invoice
- **AND** a matching receipt shows that the request is queued and offers a fresh case read

#### Scenario: Prevent an ineligible fresh rerun
- **WHEN** the case is rejected, queued or running, readiness is blocked, or the viewer lacks owner authority
- **THEN** the workspace does not offer a fresh rerun submission

#### Scenario: Recover an uncertain enqueue
- **WHEN** a dispatched rerun does not return a validated receipt or a definite rejection
- **THEN** the owner can retry the same command and key with fresh proof
- **AND** the workspace does not submit another command automatically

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

### Requirement: Reference-aligned queue composition
The queue SHALL follow the pinned final mock hierarchy: procurement eyebrow, primary exception heading, compact icon summary cards, compact filter panel, five business columns, supporting sidebar, batch strip and footer. It SHALL preserve exact amounts, unknowns, authorized server search/count/paging and existing summary selection/reset semantics.

#### Scenario: Compact desktop queue
- **WHEN** an authorized reader opens the queue at desktop width
- **THEN** supplier initials/name and invoice share one column, followed by Reconciliation result, Invoice amount, Price variance and Status; compact rows preserve inspectable long text, PO context and current/historical processing detail. Price variance shows the server-supplied price-only total when available, with individual accepted comparisons available in case detail

#### Scenario: Summary scope and compact filters
- **WHEN** a reader inspects mixed currencies or follows a supplier/batch-filtered deep link
- **THEN** exact per-currency values and coverage remain accessible, both review cards select the same cohort, and the visible filterbar contains only the mock’s single search field and exception selector; supplier/batch identifier fields are absent while valid deep links remain supported

#### Scenario: Narrow or unavailable queue
- **WHEN** the viewport is 390px or a read fails
- **THEN** cards and supporting content stack readably, grid overflow stays contained, loading/error/empty states remain distinct and no mock values replace unavailable results

### Requirement: Grounded supporting review context
The sidebar SHALL show a scoped suggested review and available evidence navigation only from authorized observations. The suggestion SHALL use the first actionable case in server order without claiming AI ranking. A failed or incomplete read SHALL NOT imply queue completion. Batch context SHALL identify its actual scope and distinguish processing completion from outstanding review.

#### Scenario: Suggested case and source navigation
- **WHEN** a context read returns an actionable candidate
- **THEN** the sidebar identifies the candidate and opens that case or the original linked evidence through its authorized content route without fabricated supplier notices, policy versions or source claims

#### Scenario: No actionable candidate
- **WHEN** a complete authorized context read finds no actionable candidate
- **THEN** the sidebar distinguishes no actionable matches from waiting cases, an empty selected cohort and overall review completion; failed reads show unavailable context

### Requirement: Reference-aligned case composition
The case workspace SHALL show invoice/supplier identity, status and Review next. Full checks and comparisons SHALL be collapsed by default. Duplicate inspection SHALL remain accessible from its check. Source and history SHALL sit beside review actions on desktop and stack at narrow widths. Existing corrections, relationships, reruns, receipts and revision/run inspection SHALL remain reachable without duplicate commands.

#### Scenario: Multi-line or shared finding
- **WHEN** a case contains multiple lines, issues or shared findings
- **THEN** comparisons retain exact measures and attributable participants with citations, no browser-derived reconciliation arithmetic, no invented single issue and no independently summed shared exposure

#### Scenario: Current findings after a rerun
- **WHEN** a current accepted result contains checks needing attention
- **THEN** Review next shows the first three available findings in server order with their recorded values and access to the supporting evidence and full checks
- **AND** it offers a correction shortcut only to an authorized reviewer for findings with a supported invoice correction target
- **AND** when a rerun accepts a result that clears a finding, that finding leaves Review next while unresolved findings and correction history remain available

#### Scenario: Source selection
- **WHEN** a reader selects Invoice, Purchase order, Receipt or Supplier email
- **THEN** real authorized documents and source references are selectable with explicit multiple/missing/unsupported states, guarded original retrieval and immutable values distinguished from correction overlays

#### Scenario: Supported review actions
- **WHEN** an owner prepares a correction, relationship change, rerun or decision in the recomposed view
- **THEN** existing explicit review, version binding, idempotent retry, receipt recovery and filtered Save & next behavior remain intact, with separately authorized commands and no automatic clearance or payment authority

#### Scenario: Historical and advisory content
- **WHEN** a reader inspects stale findings, historical runs or matching advice
- **THEN** current versus recorded applicability, exact run-specific values, advisory suggestions and deterministic versus human outcomes remain distinct; human resolutions never increase pass counts

### Requirement: Complete visual and interaction acceptance
Delivery SHALL account for every G01–G14 gap and visible in-scope mock interaction through implemented evidence or explicit approved disposition with owning work. It SHALL retain pinned reference/build identity, comparable synthetic data, matched desktop/390px captures, side-by-side visual review and independent review. Functional test success SHALL NOT waive unresolved visual gaps.

#### Scenario: Review acceptance package
- **WHEN** the change is presented for Done
- **THEN** the matrix maps all gaps and interactions to observed screens/states, implementation evidence or explicit user-approved exceptions, including shared-surface regression checks and retained-environment version identity

#### Scenario: Accessibility and unusual states
- **WHEN** desktop, 390px and intermediate layouts are reviewed
- **THEN** keyboard/menu/dialog/source/history navigation, dismissal/return focus, async replacement/error focus, reduced motion, contrast, long values, pending writes, stale, waiting, rejected, mixed results and loading/error/empty states have recorded evidence and unresolved discrepancies remain open

### Requirement: Explicit suggested batch scope
On organization-wide queues the batch strip SHALL describe the suggested actionable review's batch, clearly labeled as that batch rather than the whole queue. Batch-filtered queues SHALL describe the selected batch. Counts SHALL describe the whole identified batch. Without a selected batch or actionable suggestion, the strip SHALL explain that no batch context is selected.

#### Scenario: Several batches in one queue
- **WHEN** a suggested review is selected from a queue spanning batches
- **THEN** the strip identifies its batch and whole-batch processing/review totals without presenting them as organization totals

#### Scenario: Empty selected batch or absent suggestion
- **WHEN** no actionable case matches
- **THEN** an explicitly selected batch retains its own context, while an organization-wide queue shows no suggested batch instead of inventing a latest batch
