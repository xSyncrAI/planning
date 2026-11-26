# Spec Delta

## MODIFIED Requirements

### Requirement: Honest mock adaptation
The queue SHALL follow the refreshed mock's review layout, search, summary-card status filters and invoice/exposure columns using actual API data. Unavailable aggregate counts, metrics and suggested reviews SHALL be identified as unavailable. A row SHALL NOT invent an exception classification absent from its response. Populated sample business results SHALL NOT be embedded in runtime pages.

#### Scenario: No aggregate API
- **WHEN** the queue has one page of cases but no organization totals or aggregate endpoint
- **THEN** it shows the loaded-page size or unavailable aggregate copy without presenting that page as the whole organization or fetching every page to calculate totals

#### Scenario: Intake exists before case production
- **WHEN** finalized evidence exists but the server returns no cases
- **THEN** the queue explains that no cases exist yet without creating cases or claiming successful reconciliation

## ADDED Requirements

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
