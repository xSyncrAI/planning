## MODIFIED Requirements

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
