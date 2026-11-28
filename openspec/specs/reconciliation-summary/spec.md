# reconciliation-summary Specification

## Purpose

Provide authoritative reconciliation aggregates for organization and batch views while keeping operational activity separate from independently measured evaluation quality.

## Requirements

### Requirement: Scoped summary and evaluation reads
Summary and evaluation reads SHALL require current owner, reviewer or viewer membership in the requested organization. Organization summaries SHALL support an optional batch filter. Batch reads SHALL return indistinguishable not-found responses for missing and foreign batches. Unknown, duplicate or malformed query parameters SHALL be rejected.

#### Scenario: Foreign batch
- **WHEN** an authorized organization reader requests a batch belonging to another organization
- **THEN** both read representations return the same not-found response as an unknown batch without exposing its metadata

#### Scenario: Membership revoked
- **WHEN** a previously authorized reader loses membership before a read
- **THEN** the read is denied rather than returning cached aggregate data

#### Scenario: Invalid filter
- **WHEN** a reader supplies duplicate batch filters, an invalid UUID or an unsupported query parameter
- **THEN** the API rejects the query with a documented validation error

### Requirement: Explicit aggregate scope and units
Operational summaries SHALL identify organization, selected batch, observation time and case counting unit. They SHALL include batch totals and totals by persisted batch state, invoice-case totals and denominators for each count group. Each case SHALL count once regardless of lines, requests, retries or historical results. Batch totals SHALL include authorized batches without cases.

#### Scenario: Upload before Start analysis
- **WHEN** a batch contains finalized invoices but no cases have been created
- **THEN** the batch is counted and invoice-case totals are zero without synthesizing cases or claiming completed processing

#### Scenario: Retried analysis
- **WHEN** one invoice case has several requests and results
- **THEN** the invoice-case denominator remains one

### Requirement: Separate current state dimensions
Summaries SHALL expose separate processing, accepted-analysis freshness and outcome count groups under existing case-state semantics. Outcome buckets SHALL partition cases into pending, stale, awaiting_review, awaiting_information, auto_cleared, human_resolved and rejected. Rejection SHALL take precedence; historical outcomes SHALL NOT count as current clearance.

#### Scenario: Stale clearance
- **WHEN** changed evidence makes an accepted auto-clearance stale
- **THEN** the case leaves current auto-cleared counts and enters the stale bucket while retaining its separate processing state

#### Scenario: Failed unchanged rerun
- **WHEN** an unchanged rerun fails but accepted clearance remains current
- **THEN** the case counts as processing failed and outcome auto_cleared in separate groups

#### Scenario: Rejected stale case
- **WHEN** a rejected case also has stale accepted analysis
- **THEN** its outcome bucket is rejected, and its freshness remains represented separately

### Requirement: Processing completion is explicit
The summary SHALL distinguish total created invoice cases from cases whose current processing state is completed. Completed processing SHALL NOT imply accepted current analysis, business clearance or evaluation correctness. Each processing, freshness and outcome group SHALL sum to the invoice-case denominator, using an explicit never-analyzed freshness bucket.

#### Scenario: Pending work
- **WHEN** ten cases exist and three are queued
- **THEN** total cases includes the queued cases while completed-processing counts exclude them

### Requirement: Queue-compatible review and attention counts
Review-required totals SHALL count awaiting_review and awaiting_information cases. Attention counts SHALL count distinct review-required cases per supported queue exception type using current accepted findings and existing queue filter semantics. A case with multiple types SHALL count once per type; category overlap SHALL be explicit, and category totals SHALL NOT be described as unique finding counts.

#### Scenario: Multiple findings and shared shortage
- **WHEN** two review cases share one shortage and one case has several price findings
- **THEN** quantity attention counts two cases, price attention counts one case, and neither count claims the number of distinct shared findings

#### Scenario: Stale findings
- **WHEN** a case with a prior price issue becomes stale
- **THEN** its old finding does not contribute to current review attention counts

### Requirement: Exact review amounts and coverage
Amount under review SHALL sum current invoice totals of review-required cases once per case, separately per currency using exact decimal strings. Responses SHALL identify eligible, included and excluded case counts and missing amount or currency coverage. These amounts SHALL be labeled invoice value, not discrepancy, loss or payment authority. Unknown coverage SHALL NOT be converted to zero.

#### Scenario: Mixed currencies and missing values
- **WHEN** review cases contain USD and EUR totals and one missing amount
- **THEN** USD and EUR totals remain separate, the missing amount is excluded with disclosed coverage, and no combined money total is returned

#### Scenario: Empty review set
- **WHEN** no cases require review
- **THEN** the response contains no currency totals and zero eligible cases without inventing a currency

### Requirement: Separate evaluation availability
Evaluation reads SHALL remain separate from operational counts and return eligible published aggregates only for their declared organization and batch scope. Without an eligible publication they SHALL retain no_published_evaluation, null dataset/run identity and unavailable metrics. Filenames, synthetic origin and workflow success SHALL NOT establish evaluation membership or quality.

#### Scenario: Successful synthetic batch
- **WHEN** a synthetic batch has current accepted outcomes but no authorized published evaluation
- **THEN** its operational counts are available while evaluation remains unavailable without an accuracy claim

### Requirement: Explicit unavailable metric values
Evaluation entries SHALL identify measure and counting unit, availability and reason. Unmeasured entries SHALL retain null value, numerator and denominator; undefined entries SHALL have a null value with the recorded denominator and reason. Measured entries SHALL preserve real zeroes and declared numerators/denominators. The fixed catalog SHALL cover unsafe auto-clear rate, unsafe cases over review-required ground truth, exception precision and recall, extraction correctness, evidence traceability, structured-output validity, latency, retries and failure isolation. Unmeasured values SHALL NOT appear as zero or perfect scores.

#### Scenario: No measured denominator
- **WHEN** evaluation results have not been published
- **THEN** each catalog entry reports unavailable with null value, numerator and denominator rather than using live case counts as ground truth

### Requirement: Runtime evaluation isolation
Summary and evaluation reads SHALL NOT access restricted labels, manifests, expected values, seeds or held-out files, or add runtime grants to evaluation storage. Responses SHALL exclude private paths, secrets and per-case expected outcomes. Measured-result computation SHALL remain outside runtime reads; reads SHALL access only allowlisted published aggregates through the evaluation-publication contract.

#### Scenario: Restricted labels exist
- **WHEN** sealed datasets or labels exist outside runtime authority
- **THEN** reads do not inspect or disclose the restricted records and return unavailable unless a separately authorized aggregate publication exists

#### Scenario: Published batch measurement
- **WHEN** an eligible independent report includes an explicit aggregate slice for the authorized batch
- **THEN** evaluation returns that slice with dataset/run identity, actual sample sizes and measured metric statuses

### Requirement: Consistent bounded read-only responses
Each response SHALL use one consistent authorized database snapshot and SHALL have no business side effects. Responses SHALL contain aggregates rather than unbounded cases or currency lists. Required dependency failure, query timeout, response-limit overflow or incomplete aggregation SHALL return safe unavailability instead of partial counts or an empty success. Responses SHALL be non-cacheable.

#### Scenario: Concurrent correction or result acceptance
- **WHEN** a case changes during a summary read
- **THEN** all returned groups describe the same snapshot rather than mixing before and after states

#### Scenario: Database unavailable
- **WHEN** persistence cannot be reached
- **THEN** the API returns service unavailable without reporting zero cases or leaking database details

#### Scenario: Aggregate exceeds response budget
- **WHEN** currency cardinality or serialized size exceeds the documented response limit
- **THEN** the API returns safe unavailability without truncating totals

### Requirement: Versioned consumer contracts
The API SHALL publish additive versioned response/error schemas and executable examples for organization summary, batch summary and batch evaluation reads. Existing contracts and database-free diagnostics SHALL remain valid. Documentation SHALL define count units, state precedence, coverage, unavailable measures and the Overview handoff.

#### Scenario: Existing consumer
- **WHEN** the additive summary contracts are published
- **THEN** pinned case/intake/workflow consumers continue to pass independent contract checks and summary examples disclose unavailable evaluation metadata
