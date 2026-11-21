# reconciliation-overview Specification

## Purpose

Present authoritative reconciliation activity and invoice review coverage with understandable case drill-downs in the authenticated organization workspace.

## Requirements

### Requirement: Scoped operational Overview
Overview SHALL read the selected organization's summary, display organization-wide scope and observation time, and provide explicit Refresh. Values SHALL come from the authorized summary rather than loaded case pages. Uploads and finalized evidence SHALL NOT imply created cases or completed analysis.

#### Scenario: Finalized evidence without cases
- **WHEN** a successful summary reports batches but zero invoice cases
- **THEN** Overview shows the real batch count and a no-cases explanation without claiming processing or review completion

### Requirement: Count semantics and state context
Overview SHALL show completed processing as Invoices processed, total invoice cases, current auto-cleared and review-required counts with explicit case denominators. Processing, freshness and outcome groups SHALL remain separately inspectable, including pending, stale, never-analyzed and failed counts. Processing completion SHALL NOT imply clearance or evaluation correctness.

#### Scenario: Failed rerun retains clearance
- **WHEN** the summary reports failed processing and current auto-clearance for the same case
- **THEN** both groups remain visible without treating failure as loss of accepted clearance

#### Scenario: Historical clearance
- **WHEN** prior clearance is stale
- **THEN** Overview uses the server's stale outcome and never adds historical clearance to the current auto-cleared count

#### Scenario: Large count
- **WHEN** a valid integer-string count exceeds safe floating-point integer precision
- **THEN** its displayed value and denominator retain their exact digits

### Requirement: Exact invoice review value
Overview SHALL label money as Invoice value under review, show exact totals separately per currency, and disclose eligible, included, excluded and missing amount/currency counts. It SHALL NOT combine currencies, derive discrepancy or loss, round through floating point or replace unknown coverage with zero.

#### Scenario: Mixed currency and incomplete coverage
- **WHEN** review cases contain USD, EUR and missing values
- **THEN** both currency totals retain exact values and incomplete coverage is visible without a combined money total

#### Scenario: No known totals
- **WHEN** eligible review cases exist but all are excluded
- **THEN** the value is unavailable with coverage rather than zero

#### Scenario: Empty review set
- **WHEN** no cases require review
- **THEN** Overview states no invoice value under review without inventing a currency

### Requirement: Attention and matching queue links
Overview SHALL show all supported attention categories as distinct review-case counts with review-required denominators and an overlap explanation. Review-required and each category SHALL offer separate Awaiting review and Awaiting information links using existing single-status filters. Category links SHALL preserve the validated API type/scope descriptors and SHALL NOT claim either link alone represents the combined count.

#### Scenario: Both review statuses
- **WHEN** a category includes cases in both review statuses
- **THEN** its two links open the respective filtered queues without comma-separated statuses or fabricated per-status category counts

#### Scenario: Multiple categories
- **WHEN** one case participates in several categories
- **THEN** Overview explains overlap and does not sum category counts as a unique-case total

#### Scenario: Other outcome drill-downs
- **WHEN** a reader opens auto-cleared, pending, stale, human-resolved or rejected outcomes
- **THEN** the queue receives the matching supported status filter; processing-only counts do not link to a falsely equivalent outcome filter

### Requirement: Grounded review candidate and context
The mock-aligned sidebar SHALL show a bounded server-ordered case from awaiting review, falling back to awaiting information only when the first query succeeds empty. It SHALL label the candidate without claiming priority, display real identity and state, and link to read-only case inspection. Supporting evidence claims and policy metadata SHALL appear only when supported by retrieved data.

#### Scenario: Waiting candidate
- **WHEN** the awaiting-review query is empty and awaiting-information returns a case
- **THEN** the sidebar labels its waiting status and offers real case inspection without claiming it is ready for a decision

#### Scenario: Candidate unavailable
- **WHEN** candidate discovery fails or both queries succeed empty
- **THEN** the sidebar distinguishes unavailable from no current review candidate while retaining independently successful summary data

#### Scenario: Live data changes
- **WHEN** candidate and summary observations differ after concurrent changes
- **THEN** the UI does not claim they are one frozen snapshot, and case inspection fetches current scoped detail

### Requirement: Safe request lifecycle
Overview SHALL clear private summary and candidate data on session, identity or organization changes and prevent late responses from restoring them. Loading, valid empty success, denial, malformed response and dependency failure SHALL be distinct. Retry and Refresh SHALL perform reads only. A 401 SHALL use the established session handoff; a 403 SHALL remove private content and show denied access.

#### Scenario: Switch during request
- **WHEN** the former organization's response arrives after a switch
- **THEN** no former totals, candidate, links or error repopulate the new scope

#### Scenario: Summary failure
- **WHEN** summary retrieval fails or its scope/schema is invalid
- **THEN** counts and amounts are unavailable with explicit retry and a safe correlation reference when supplied, never an empty or zero success

#### Scenario: Refresh failure
- **WHEN** an explicit refresh fails after successful display
- **THEN** the refreshed section reports unavailable rather than presenting old values as current

### Requirement: Mock-aligned accessible actions
Overview SHALL retain the mock's heading, summary cards, attention list and sidebar hierarchy using real context. Read actions SHALL be keyboard-operable with visible focus and announced loading/errors. Desktop and 390-pixel layouts SHALL avoid page overflow, including long currency labels and exact amounts. New batch SHALL open the existing owner creation flow without issuing a creation mutation on navigation.

#### Scenario: Narrow-screen review
- **WHEN** the reader refreshes, activates a queue link and inspects a candidate at 390 pixels using a keyboard
- **THEN** controls remain readable and focusable with usable headings, history and no page-level horizontal overflow

#### Scenario: Viewer access
- **WHEN** a viewer opens Overview
- **THEN** read content is available under current authority and owner-only New batch is absent

#### Scenario: Owner creates a batch
- **WHEN** an owner activates New batch
- **THEN** the existing batch creation dialog opens, cancellation creates nothing, and explicit submission uses the established intake protections

### Requirement: Honest operational claims
Overview SHALL describe operational counts without fabricated performance, accuracy or evaluation claims. Unavailable policy, latest-batch and evidence explanation data SHALL remain explicitly unavailable or be replaced with supported processing/freshness context. Clearance SHALL NOT imply payment authorization.

#### Scenario: Successful processing
- **WHEN** all current processing is completed
- **THEN** Overview makes no measured quality claim, copies no sample identity/policy/date, and retains the payment-authority boundary
