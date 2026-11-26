# Spec Delta

## ADDED Requirements

### Requirement: Combined review collection filter
The case collection SHALL accept cohort=review_required as the union of awaiting_review and awaiting_information under existing effective-state precedence. It SHALL compose with search, exception, supplier and batch filters. Cohort and status SHALL be mutually exclusive; unsupported, duplicate or conflicting filters SHALL return validation errors. Existing single-status and unfiltered reads SHALL remain compatible.

#### Scenario: Combined review pagination
- **WHEN** review-required results span several pages and include waiting cases
- **THEN** one deterministic server continuation traverses both statuses without merging independent status pages or including stale, rejected, cleared or processing-pending cases

#### Scenario: Filter-bound continuation
- **WHEN** a cohort cursor is reused with a different status, cohort, search, supplier, type, batch or organization
- **THEN** it is rejected rather than rebound to a different collection

#### Scenario: Conflicting selectors
- **WHEN** a request supplies both cohort and status or repeats cohort
- **THEN** it receives a documented validation error without applying an arbitrary selector

### Requirement: Exact filtered collection count
Case collection responses SHALL include total_count as an exact nonnegative integer string for all matches before cursor pagination. Count and rows SHALL use the same authorized database snapshot and effective predicates. Counting SHALL NOT fetch all rows into the browser or change bounded page behavior. Failed or timed-out counts SHALL return safe unavailability rather than partial or fabricated totals.

#### Scenario: Search on later page
- **WHEN** a reader requests a continuation under search, type and batch filters
- **THEN** total_count describes the whole matching collection, not the page length or only remaining rows

#### Scenario: Empty match
- **WHEN** no case matches the authorized predicates
- **THEN** total_count is "0", items is empty and no continuation is returned

#### Scenario: Concurrent state change
- **WHEN** a case changes while the collection read runs
- **THEN** count and returned rows reflect one snapshot; separate summary observations remain explicitly live and can differ

#### Scenario: Authority or dependency failure
- **WHEN** membership is revoked or required count persistence is unavailable
- **THEN** the read is denied or safely unavailable and does not disclose a foreign count or report an empty successful queue

### Requirement: Additive queue count contracts
Published case collection contracts SHALL document cohort selection, selector conflicts, exact total_count and cursor binding, with executable examples. Existing case status values and single-status consumers SHALL remain supported. Counts and filters SHALL introduce no business writes, provider calls or evaluation-label access.

#### Scenario: Existing consumer
- **WHEN** an existing single-status client reads the updated collection
- **THEN** its status meaning, order, bounded rows and continuation semantics remain unchanged alongside the additive count
