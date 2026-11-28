# Spec Delta

## ADDED Requirements

### Requirement: Reference-aligned queue composition
The queue SHALL follow the pinned final mock hierarchy: procurement eyebrow, primary exception heading, compact icon summary cards, compact filter panel, five business columns, supporting sidebar, batch strip and footer. It SHALL preserve exact amounts, unknowns, authorized server search/count/paging and existing summary selection/reset semantics.

#### Scenario: Compact desktop queue
- **WHEN** an authorized reader opens the queue at desktop width
- **THEN** supplier initials/name and invoice share one column, followed by Reconciliation result, Invoice amount, Discrepancy / exposure and Status; compact rows preserve inspectable long text, PO context and current/historical processing detail

#### Scenario: Summary scope and compact filters
- **WHEN** a reader inspects mixed currencies or follows a supplier/batch-filtered deep link
- **THEN** exact per-currency values and coverage remain accessible, both review cards select the same cohort, and the visible filterbar contains only the mock’s single search field and exception selector; supplier/batch identifier fields are absent while valid deep links remain supported

#### Scenario: Narrow or unavailable queue
- **WHEN** the viewport is 390px or a read fails
- **THEN** cards and supporting content stack readably, grid overflow stays contained, loading/error/empty states remain distinct and no mock values replace unavailable results

### Requirement: Grounded supporting review context
The sidebar SHALL show a scoped suggested review, available evidence navigation and processing context only from authorized observations. It SHALL explain server ordering without claiming AI ranking. A failed or incomplete read SHALL NOT imply queue completion. Batch context SHALL identify its actual scope and distinguish processing completion from outstanding review.

#### Scenario: Suggested case and source navigation
- **WHEN** a context read returns an actionable candidate
- **THEN** the sidebar identifies the candidate, states its ordering basis, and opens that case or real linked evidence without fabricated supplier notices, policy versions or source claims

#### Scenario: No actionable candidate
- **WHEN** a complete authorized context read finds no actionable candidate
- **THEN** the sidebar distinguishes no actionable matches from waiting cases, an empty selected cohort and overall review completion; failed reads show unavailable context

### Requirement: Reference-aligned case composition
The case workspace SHALL show invoice/supplier identity and status, compact authoritative metadata, evidence-backed comparisons and duplicate inspection before a desktop source/history column beside an explanation/check/decision column. Narrow widths SHALL stack deliberately. Existing corrections, relationships, reruns, receipts and revision/run inspection SHALL remain reachable without duplicate commands.

#### Scenario: Multi-line or shared finding
- **WHEN** a case contains multiple lines, issues or shared findings
- **THEN** comparisons retain exact measures and attributable participants with citations, no browser-derived reconciliation arithmetic, no invented single issue and no independently summed shared exposure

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
