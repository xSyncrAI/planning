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
Rows SHALL distinguish queue status, processing and analysis freshness, including pending, awaiting information and stale analysis. Last accepted outcomes SHALL remain historical when stale. Monetary strings SHALL retain decimal precision and per-row currency; unknown supplier, amount, currency or discrepancy SHALL remain unknown. The UI SHALL NOT calculate reconciliation results or imply payment authorization.

#### Scenario: Stale clearance
- **WHEN** a case has stale accepted clearance and no current outcome
- **THEN** the queue labels it stale and the prior clearance is identified only as historical

#### Scenario: Failed unchanged rerun
- **WHEN** a case has failed processing but retains current accepted clearance
- **THEN** both facts are visible without turning the failed rerun into a business discrepancy

#### Scenario: Unknown exposure
- **WHEN** discrepancy is null or currency is missing
- **THEN** the UI shows explicit unknown values without substituting zero, USD or a derived loss

### Requirement: Context-preserving case opening
Opening a case SHALL preserve search, filters, page size and current page context for Back to queue and browser history. Return navigation SHALL restore the initiating row's focus and scroll when available. Reloaded queue URLs SHALL recover valid query context; direct case links without queue context SHALL offer a safe default queue return. Context SHALL NOT confer organization authority.

#### Scenario: Return to a filtered later page
- **WHEN** a reader opens a row on a filtered later page and returns through Back to queue or browser Back
- **THEN** the same query and page context are restored and focus returns to the initiating row if it remains present

#### Scenario: Refresh or direct link
- **WHEN** a reader reloads a queue URL or directly opens a case URL
- **THEN** valid query context is recovered for the queue, and the case remains session-gated with a usable internal return path

### Requirement: Minimal read-only case destination
The case destination SHALL fetch current scoped detail and show invoice identity, supplier, PO, amount/currency, pack/version, input revision, concurrency version and explicit state. Missing accepted analysis SHALL remain explicit. This initial destination SHALL NOT expose corrections, reruns, decisions, fabricated explanations or a claim that the full review workspace is delivered.

#### Scenario: Open pending case
- **WHEN** a reader opens a case with no accepted analysis
- **THEN** persisted header and pending state appear without generated findings, passing checks or decision controls

#### Scenario: Unknown or foreign case
- **WHEN** scoped detail returns not found
- **THEN** a generic unavailable-case message and safe queue return appear without disclosing a foreign case's identity

### Requirement: Honest mock adaptation
The queue SHALL follow the refreshed mock's review layout, search, summary-card status filters and invoice/exposure columns using actual API data. Unavailable aggregate counts, metrics and suggested reviews SHALL be identified as unavailable. A row SHALL NOT invent an exception classification absent from its response. Populated sample business results SHALL NOT be embedded in runtime pages.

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
The queue SHALL offer native button cards for Invoices processed, Auto-cleared, Review required and Amount under review, using authorized organization or batch summaries. Invoices processed SHALL select all cases; Auto-cleared SHALL select current cleared cases. Both review cards SHALL select awaiting_review plus awaiting_information and share pressed/selected state. Loading or failed aggregates SHALL remain explicitly unavailable.

#### Scenario: Review cohort
- **WHEN** either review card is activated
- **THEN** both review cards are pressed and the server-paginated table includes both review statuses, excluding other outcomes

#### Scenario: All cases versus completed processing
- **WHEN** the summary contains unfinished cases
- **THEN** Invoices processed displays the all-case count with an explicit total-created-cases explanation and separate completed-processing context, and selects all cases without claiming all completed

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
