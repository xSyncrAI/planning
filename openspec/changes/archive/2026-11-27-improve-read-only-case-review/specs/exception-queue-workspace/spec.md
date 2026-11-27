## ADDED Requirements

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
order within each loaded page. Counts and completion claims SHALL be page-scoped.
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
