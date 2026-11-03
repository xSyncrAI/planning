# synthetic-fixture-expectations Specification

## Purpose

Define the expected check results, coverage rules, duplicate handling, decision effects, and case outcomes that synthetic fixture labels assert for the procure-to-pay Business Pack.

## Requirements

### Requirement: Check result values
Each completed business check SHALL have result `pass`, `fail`, `unable_to_evaluate`, or `not_applicable`. Missing prerequisites SHALL yield `unable_to_evaluate`. `not_applicable` SHALL be reserved for explicit policy non-applicability, and v0.1 declares no such case. Unsupported input SHALL be an issue category or reason, not a result value.

#### Scenario: Missing PO
- **WHEN** an invoice has no confirmed PO
- **THEN** price, coverage, and PO-ceiling checks are `unable_to_evaluate`, not `not_applicable`


### Requirement: Established unsupported conditions
An established unsupported condition SHALL make the compatibility check that detects it `fail` with an unsupported issue category. Checks that depend on compatibility SHALL be `unable_to_evaluate`. The issue category SHALL keep such failures out of business-exception metrics.

#### Scenario: Unit incompatibility
- **WHEN** an invoice line unit is `BOX` and its PO line unit is `EA`
- **THEN** the unit-compatibility check fails with an unsupported unit-conversion issue that is not counted as a business exception, and dependent quantity and price checks are `unable_to_evaluate`

#### Scenario: Unsupported currency
- **WHEN** an invoice currency is `EUR`
- **THEN** the currency check fails with an unsupported-currency issue and the unit-price comparison is `unable_to_evaluate`

### Requirement: Execution state separate from results
Check execution state (`not_run`, `pending`, `processing_failed`, `completed`) SHALL be separate from check results. A check that did not complete SHALL NOT be reported as pass or ordinary fail.

#### Scenario: Processing failure
- **WHEN** analysis fails before the price check completes
- **THEN** the price check has execution state `processing_failed` and no business result

### Requirement: Proven failures preserved
A failure established by sufficient trustworthy evidence SHALL be reported as `fail` even when other inputs are unknown or uncertain.

#### Scenario: Arithmetic without PO
- **WHEN** a line states 10 × 20.0000 = 210.00 and the invoice has no PO
- **THEN** line arithmetic fails while PO-dependent checks are unable to evaluate

### Requirement: Check dependencies
Invoice and line arithmetic SHALL run independently of supplier and PO links. PO link SHALL require a confirmed supplier and matching PO supplier. PO-line link SHALL depend on PO, line reference or candidates, and item, not on unit. Unit-price comparison SHALL require a confirmed PO-line link, compatible unit, and invoice and PO currencies both known and USD.

#### Scenario: Unsupported PO currency
- **WHEN** a USD invoice links to a PO whose currency is `EUR`
- **THEN** the unit-price comparison and price metrics are `unable_to_evaluate` and the PO price is never treated as USD

#### Scenario: Unit mismatch does not disprove the link
- **WHEN** PO number, PO line, and item match but units differ
- **THEN** the PO-line link is not failed because of the unit alone

### Requirement: Required-field gate
Auto-clearance SHALL require a confirmed supplier and PO link and known invoice number, invoice date, currency, tax, shipping, discount, invoice total, and for each line its line number, confirmed PO-line link, item code, quantity, unit, unit price, and line amount. A missing required field SHALL make the gate `unable_to_evaluate` even if no other check uses it.

#### Scenario: Missing invoice date
- **WHEN** every other check passes but the invoice date is missing
- **THEN** the case is not auto-cleared

### Requirement: Zero tolerance and per-line rounding
v0.1 SHALL compare unit prices and quantities exactly. Each expected line amount SHALL equal `ROUND_HALF_UP(quantity × unit_price, 2)` with exact decimal arithmetic. The expected invoice total SHALL equal the sum of stated line amounts plus tax plus shipping minus discount. Each line SHALL be validated separately.

#### Scenario: Rounding to the stated amount
- **WHEN** a line states 3 × 33.3333 = 100.00
- **THEN** line arithmetic passes, while a stated 99.99 fails by 0.01

#### Scenario: Half-up per line
- **WHEN** two lines each compute 2.5 × 0.0500 = 0.125
- **THEN** each expected line amount is 0.13 and their sum is 0.26

#### Scenario: Offsetting line errors
- **WHEN** one line overstates by 10.00, another understates by 10.00, and the total equals the stated lines
- **THEN** the total check passes and both line arithmetic checks fail

#### Scenario: Exact price boundary
- **WHEN** an invoice unit price is 100.0001 against a PO price of 100.0000
- **THEN** the price check fails, while 100.0000 passes

### Requirement: Discrepancy metrics separate from eligibility
Discrepancy amounts SHALL be computed from exact values and rounded only for display. Labels SHALL distinguish exact and displayed amounts. Independently rounded exposures SHALL NOT be summed without a defined aggregation policy, and overlapping price and quantity exposures SHALL NOT be added into one loss.

#### Scenario: Multiple blockers
- **WHEN** an invoice bills 60 × 105 against PO price 100 with 50 received
- **THEN** price variance 300.00 and unsupported quantity value 1050.00 are reported separately

### Requirement: Multi-line labeling
Labels SHALL identify the invoice line affected by a line-scoped exception, while the case outcome reflects all lines.

#### Scenario: One failing line
- **WHEN** a two-line invoice has a passing line and a line with a quantity shortfall
- **THEN** the exception is labeled on the second line and the case is `awaiting_review`

### Requirement: Repeated PO-line mappings
Two lines of one invoice mapped to the same PO line SHALL be unsupported structure in v0.1, not evidence of duplicate billing or invalidity. Lines SHALL be preserved and routed to review without merging or auto-clearance.

#### Scenario: Repeated mapping
- **WHEN** lines 1 and 2 of one invoice both reference PO line 1
- **THEN** the case is `awaiting_review` with an unsupported-structure issue and its affected coverage checks are `unable_to_evaluate`

### Requirement: Receipt eligibility
A receipt line SHALL count toward a PO line only when it is in the frozen snapshot, matches supplier, PO, PO line, item, and unit, has positive quantity, and passes relationship validation. Each receipt line key SHALL count once. Receipt dates SHALL NOT be compared with invoice dates; this is current-snapshot reconciliation.

#### Scenario: Aggregated partial receipts
- **WHEN** receipt lines of 30 and 20 units match one PO line and an invoice line bills 50
- **THEN** coverage passes

### Requirement: Shared-receipt coverage check
Coverage SHALL compare aggregate demand per PO line with eligible receipts, as a comparison and not an allocation or reservation. No FIFO, date, or ID priority SHALL apply. If demand exceeds receipts, all participating cases SHALL require review. The shortfall SHALL be a PO-line metric, not each case's exposure.

#### Scenario: Contending invoices
- **WHEN** two invoices each bill 40 against 50 received on one PO line
- **THEN** both coverage results fail, both cases require review, and a single 30-unit shortfall is reported for the PO line

#### Scenario: Demand fits
- **WHEN** two invoices bill 20 and 25 against 50 received
- **THEN** both coverage results pass and other blockers may still prevent clearance

### Requirement: Cumulative PO quantity ceiling
The sum of participating invoice-line quantities on a PO line SHALL NOT exceed its ordered quantity. This check SHALL be separate from coverage and evaluated with the same demand rules.

#### Scenario: Over-receipt does not hide over-billing
- **WHEN** ordered quantity is 60, receipts total 80, and two invoices bill 40 each
- **THEN** coverage passes and the PO quantity ceiling fails for both

#### Scenario: Boundary demand
- **WHEN** demand equals 60.000 against ordered 60 or 50 against received 50
- **THEN** the check passes, while 60.001 or 50.001 fails

### Requirement: Confirmed and potential demand
Confirmed demand SHALL include active, non-rejected, confirmed lines. Potential demand SHALL include unconfirmed candidate and repeated-mapping lines once per candidate PO line, as an upper bound. Both SHALL use validated positive quantities in compatible units; others are unbounded and never summed. Order: untrustworthy limit is unable; confirmed over a trustworthy limit fails; unbounded demand is unable; confirmed plus potential within limit passes; otherwise unable.

#### Scenario: Upper bound fits
- **WHEN** confirmed demand is 40, a candidate line has 30, and 100 are received
- **THEN** coverage passes

#### Scenario: Upper bound exceeds
- **WHEN** confirmed demand is 40, a candidate line has 30, and 50 are received
- **THEN** coverage is `unable_to_evaluate`

#### Scenario: Proven shortfall despite uncertainty
- **WHEN** confirmed demand is 40, a candidate line has 30, and 35 are received
- **THEN** coverage fails

#### Scenario: Untrustworthy limit
- **WHEN** a receipt line key on the PO line has conflicting quantities and confirmed demand is 40
- **THEN** coverage is `unable_to_evaluate`, not a proven failure

#### Scenario: Incompatible unit excluded from the sum
- **WHEN** a confirmed line bills 40 `BOX` against a PO line in `EA`
- **THEN** its quantity is not added to confirmed demand and coverage on that PO line is `unable_to_evaluate`

#### Scenario: Repeated mapping as potential demand
- **WHEN** a repeated-mapping invoice has lines of 20 and 20, another invoice confirms 15, and 60 are received
- **THEN** the other invoice's coverage passes because 55 fits, and the repeated lines are excluded from confirmed demand

### Requirement: Candidate completeness
A candidate set SHALL be trustworthy only when fixture assumptions declare all relevant PO lines present, item codes canonical without aliases, and only verified identity fields exclude candidates. AI confidence, fuzzy matching, missing PO alone, or syntactically valid but unverified extracted codes SHALL NOT establish completeness or narrow scope.

#### Scenario: Trustworthy empty set
- **WHEN** a confirmed supplier has no PO line with an invoice's verified item code
- **THEN** the unmatched case is `awaiting_review` and unrelated PO lines are not blocked

#### Scenario: Unverified extracted item code
- **WHEN** the only item code comes from unverified PDF extraction
- **THEN** it does not narrow the candidate scope and the scoped-uncertainty rule applies

### Requirement: Scoped uncertainty blocking
An active invoice line with unknown quantity, incompatible unit, or no trustworthy candidate set SHALL keep its case in review and make coverage-dependent checks `unable_to_evaluate` on every PO line in its trustworthy candidate set (from a confirmed PO line, PO, or supplier), else on the batch. Missing candidates SHALL NOT be treated as zero demand.

#### Scenario: Unknown quantity for a confirmed supplier
- **WHEN** a confirmed-supplier invoice without PO or item code has an unreadable quantity
- **THEN** coverage checks on that supplier's PO lines are `unable_to_evaluate`

#### Scenario: Unknown supplier
- **WHEN** an invoice's supplier cannot be established
- **THEN** coverage-dependent auto-clearance is blocked for the batch

### Requirement: Duplicate candidate rule
Two invoice records SHALL be duplicate candidates when their confirmed supplier and exact case-sensitive `invoice_number` match across the complete declared registry. Amount or PO differences SHALL NOT prevent detection. No automatic rejection SHALL occur. Fuzzy invoice-number matching SHALL be a declared limitation.

#### Scenario: Different amount
- **WHEN** two records of one confirmed supplier share invoice number INV-7001 with amounts 1000.00 and 1050.00
- **THEN** both are duplicate candidates with the difference shown

### Requirement: Duplicate uncertainty scope
A registry record with unknown invoice number SHALL make duplicate detection `unable_to_evaluate` for cases of its confirmed supplier; unknown supplier SHALL affect cases with the same invoice number; both unknown SHALL affect the batch. An already detected candidate SHALL remain reported.

#### Scenario: Unknown invoice number
- **WHEN** a confirmed-supplier record lacks an invoice number
- **THEN** other cases of that supplier cannot receive a duplicate-detection pass

### Requirement: Detection and disposition separation
Automated duplicate detection SHALL be preserved after human disposition. A human resolution SHALL be recorded as resolution of the issue with decision provenance, not as an algorithmic pass. A previously rejected candidate SHALL NOT create a new unresolved issue on each rerun while the resolution remains applicable.

#### Scenario: Rerun after resolution
- **WHEN** the retained case is rerun with an unchanged candidate set
- **THEN** detection history remains and the existing resolution still applies

### Requirement: Scoped human decisions
Core MVP 1 decisions SHALL apply to individual cases, each with actor, authorization, rationale, inspectable evidence references, and expected case version. A multi-case retain/reject action SHALL be outside core scope unless separately approved.

#### Scenario: Duplicate pair disposition
- **WHEN** a reviewer handles a duplicate pair
- **THEN** a rejection is recorded on one case and a separate explicit duplicate-issue resolution on the retained case

### Requirement: Rejection requirements
An authorized rejection SHALL be permitted while analysis is pending, failed, or stale, given the current expected case version, rationale, and evidence. Decision, outcome, and history SHALL persist atomically. Late results SHALL NOT reopen or overwrite it. Rejection SHALL NOT imply analysis success.

#### Scenario: Reject while pending
- **WHEN** an authorized reviewer rejects a pending case with the current version
- **THEN** the case is `rejected` and a later analysis result does not change that outcome

### Requirement: Rejection effects on demand
A rejection SHALL create a new snapshot and request for affected coverage checks, leaving earlier snapshots immutable. Rejected records SHALL remain auditable and SHALL be excluded from active demand. Rejection alone SHALL NOT resolve a retained case, and a human resolution alone SHALL NOT exclude demand or reserve receipts.

#### Scenario: Rejection before resolution
- **WHEN** one duplicate is rejected and the retained case is rerun
- **THEN** coverage may pass but the retained case stays `awaiting_review` until its duplicate issue is explicitly resolved

### Requirement: Resolution applicability
A resolution SHALL apply only to its scoped issue. A new duplicate candidate or materially changed evidence SHALL invalidate it for closure while preserving it in history. Uncertain duplicate detection SHALL prevent closure by an existing duplicate resolution.

#### Scenario: Resolve one issue
- **WHEN** a reviewer resolves only the price issue on an invoice with price and quantity exceptions
- **THEN** the quantity issue remains open and the case stays `awaiting_review`

#### Scenario: Uncertain detection after resolution
- **WHEN** a same-supplier record with an unknown invoice number enters the registry after a duplicate resolution
- **THEN** duplicate detection is `unable_to_evaluate`, the case stays `awaiting_review`, and the resolution remains in history

#### Scenario: New candidate after resolution
- **WHEN** a third duplicate candidate appears after a resolution
- **THEN** the resolution no longer supports closure and renewed review is required

### Requirement: Business outcomes
`rejected` SHALL take precedence after an authorized rejection. Before any accepted analysis the outcome SHALL be `pending`, including after failed processing. With accepted current analysis: `auto_cleared` if all required checks pass without any resolution and no input or unsupported issue is open; `human_resolved` if at least one applicable business-exception resolution exists and all else passes; otherwise `awaiting_review`.

#### Scenario: First analysis fails
- **WHEN** a new case's first analysis fails
- **THEN** the outcome stays `pending`, not `awaiting_review`

#### Scenario: Correction alone
- **WHEN** a validated correction is followed by an accepted run in which every check passes and no exception was resolved
- **THEN** the outcome is `auto_cleared`, not `human_resolved`

#### Scenario: Retained duplicate after resolution
- **WHEN** the retained case's current analysis passes all other checks and its duplicate resolution applies
- **THEN** the outcome is `human_resolved`, not `auto_cleared`

#### Scenario: Unsupported issue cannot be resolved
- **WHEN** a case has currency `EUR` and a reviewer attempts an exception resolution
- **THEN** the case stays `awaiting_review` until a validated correction or an authorized rejection

### Requirement: Correction and link confirmation
A validated correction or reviewer-confirmed link followed by a current accepted run with every applicable required check passing SHALL yield `auto_cleared`, preserving human-assisted provenance. This SHALL NOT be an exception override. Evidence SHALL be inspectable and SHALL NOT come from labels.

#### Scenario: Confirmed supplier
- **WHEN** a reviewer confirms an ambiguous supplier by comparing the invoice remit-to address with the supplier master and the rerun passes
- **THEN** the outcome is `auto_cleared` with the reviewer's evidence references recorded

### Requirement: Processing, freshness, and outcome dimensions
Processing status, analysis freshness, and business outcome SHALL be separate dimensions. Clearance and closure SHALL require an accepted current analysis; incomplete processing SHALL NOT itself clear, close, or set `awaiting_review`. Changed inputs or context SHALL make prior analysis stale; an unchanged rerun, including a failed one, SHALL NOT. A historical clearance SHALL NOT be displayed as current.

#### Scenario: Failed rerun after a change
- **WHEN** an auto-cleared case is corrected and its rerun fails
- **THEN** freshness is stale, processing is failed, the earlier clearance is shown only as history, and the case cannot be closed on it

#### Scenario: Unchanged rerun
- **WHEN** a case is rerun without input or context changes
- **THEN** the accepted result is not marked stale merely because a rerun occurred

#### Scenario: Unchanged rerun fails
- **WHEN** an unchanged rerun of a case with an accepted current analysis fails
- **THEN** the failure is visible, the accepted analysis stays current, and the case's outcome and closure eligibility are unchanged

### Requirement: Stale case outcome
A stale case SHALL have no effective current business outcome, recorded in fixture labels as a null current outcome. Its previous accepted outcome SHALL be kept as history, and closure SHALL be blocked until an analysis on the changed inputs and context is accepted. No business outcome value `stale` SHALL exist. The fixture null current outcome SHALL correspond to the HTTP representation below.

#### Scenario: Corrected case awaiting rerun
- **WHEN** a case with accepted outcome `awaiting_review` is corrected and its rerun is queued
- **THEN** its current outcome is null, `awaiting_review` is shown as history, and the case cannot be closed

#### Scenario: Never-analyzed case
- **WHEN** a case that has never had an accepted analysis is in a batch whose context changes
- **THEN** its outcome stays `pending` and it is not stale

### Requirement: HTTP case-state representation
Over HTTP the case state SHALL follow the accepted xSyncrAI-008 `CaseState`. A stale non-rejected case SHALL have `analysis_freshness` `stale`, a null `current_outcome`, the preserved `last_accepted_outcome`, and `can_close` false. A never-analyzed case SHALL have null freshness and current outcome `pending`. No accepted analysis SHALL yield `pending` as its accepted outcome.

#### Scenario: Stale case over HTTP
- **WHEN** a case with accepted outcome `auto_cleared` receives a correction
- **THEN** its `CaseState` has freshness `stale`, `current_outcome` null, `last_accepted_outcome` `auto_cleared`, and `can_close` false

#### Scenario: First analysis failed over HTTP
- **WHEN** a case's first analysis fails
- **THEN** its `CaseState` has processing `failed`, freshness null, `current_outcome` `pending`, and no last accepted outcome

### Requirement: Batch-context invalidation
A shared-context change SHALL make every non-rejected case in that batch with an accepted analysis stale, not only the case acted on. Shared-context changes SHALL include a correction or confirmed link on any case, an authorized rejection, and a new occurrence in the batch. Each affected case SHALL stay stale until its own accepted rerun on the new snapshot. Labels SHALL cover every affected case immediately after the change, while reevaluation is pending, and after its own accepted rerun.

#### Scenario: Rejection in a shared batch
- **WHEN** one duplicate in a twelve-case batch is rejected and only the retained case is rerun
- **THEN** the retained case becomes current again, every other non-rejected case remains stale with no current outcome, and none is assumed to have rerun

#### Scenario: Resolution is not a context change
- **WHEN** a reviewer resolves a price issue on one case
- **THEN** no other case in the batch becomes stale

### Requirement: Pricing communication is not authorization
A supplier pricing email SHALL NOT authorize a price change, amend a PO, or clear a price exception.

#### Scenario: Supplier notice only
- **WHEN** an invoice bills 40 units at 105.0000 against PO price 100.0000 and only a supplier email announces 105.0000
- **THEN** the price check fails by 200.00, the email is cited as context, and the case is `awaiting_review`

### Requirement: Fixture price-resolution authority
For fixture A3, a declared synthetic reviewer role SHALL hold authority to resolve a price exception. A supporting internal EML SHALL NOT confer authority. The resolution SHALL be scoped to one invoice, line, and price issue and SHALL NOT amend the PO, resolve quantity, authorize payment, or activate a rule.

#### Scenario: Price resolved, quantity open
- **WHEN** the authorized reviewer resolves the price issue citing an internal approval email
- **THEN** the quantity issue remains open and no PO or rule changes

### Requirement: Required citation targets
Labels SHALL record required citation targets for key compared values. Quantity coverage claims SHALL cite receipt lines, price claims SHALL cite the PO line, and pricing-notice context SHALL cite the email.

#### Scenario: Quantity shortfall explanation
- **WHEN** an invoice bills 60 against 50 received
- **THEN** the required citations include the contributing receipt lines and the invoice line
