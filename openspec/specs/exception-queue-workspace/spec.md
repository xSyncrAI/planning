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
The queue SHALL follow the mock's review layout, search, status controls and invoice/exposure columns using actual API data. Unavailable aggregate counts, metrics and suggested reviews SHALL be identified as unavailable. A row SHALL NOT invent an exception classification absent from its response. Populated sample business results SHALL NOT be embedded in runtime pages.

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
