# Spec Delta

## Purpose

Deterministic, versioned evaluation of the procure-to-pay check catalogue on one frozen analysis context, producing scoped observations with exact compared values, participants, metrics and provenance for downstream analysis, explanation and application policy.

## ADDED Requirements

### Requirement: Frozen-context rule evaluation
Rule evaluation SHALL consume one immutable analysis context. That context SHALL contain:
- validated fields with raw text, correction origin and item-verification status;
- supplied link and reference-resolution states with their basis and evidence;
- supplied candidate sets with trust state and basis;
- frozen reference records and receipts;
- the invoice registry with rejection state.

For the same context and rule version, evaluation SHALL produce identical observations.

#### Scenario: Repeated evaluation
- **WHEN** the same frozen context is evaluated twice under the same rule version
- **THEN** both evaluations return identical observations, identities, compared values and derived references

### Requirement: Rule evaluation authority limits
Rule evaluation SHALL NOT create, narrow or confirm links. It SHALL NOT allocate or reserve receipts, derive case outcomes or call a model provider. It SHALL NOT read evaluation labels, plan IDs, expected candidate sets or seeds. An input that lacks information SHALL leave the dependent checks unable to evaluate; the missing information SHALL NOT be synthesized.

#### Scenario: Unconfirmed suggestion supplied
- **WHEN** a link is supplied as an unconfirmed suggestion, whatever its confidence
- **THEN** checks that require that confirmed link are `unable_to_evaluate`, and the suggestion narrows no candidate set

#### Scenario: Unverified extracted item
- **WHEN** a line's item code is extracted but unverified and its supplier is confirmed
- **THEN** the item does not narrow the candidate set, which stays all of that supplier's PO lines

### Requirement: Complete scoped check inventory
Each evaluation SHALL emit every applicable catalogue check at each scope: invoice, line, field, shared PO line and batch reference finding. Each check SHALL have an execution state, and SHALL have a result exactly when completed. A completed `pass` SHALL have a null code and no unavailable prerequisites.

#### Scenario: Unresolved supplier with clean arithmetic
- **WHEN** an invoice has no supplier ID and its name matches several suppliers, but its arithmetic is consistent
- **THEN** supplier identity, PO link, duplicate detection and PO-dependent checks are completed `unable_to_evaluate`, and the arithmetic checks pass

### Requirement: Independent and proven results
A missing prerequisite SHALL yield a completed `unable_to_evaluate`. Independent checks SHALL still run when other checks are blocked. A proven failure SHALL stay `fail` regardless of uncertainty elsewhere. The absence of an issue object SHALL NOT be represented as a passing check.

#### Scenario: Offsetting line errors
- **WHEN** one line is overstated by 10.00 and another is understated by 10.00, while the total matches the stated lines
- **THEN** each line fails `line_arithmetic` at its own scope, and the invoice total passes

### Requirement: Applicability basis
Every observation SHALL reference the link, reference-resolution, candidate-set, repeated-mapping, field and correction records it relied on. Each reference SHALL carry its confirmation method, correction origin or trust basis. A trust basis SHALL name the closed-world assumptions and the verified narrowing fields it relied on. Every reference SHALL resolve within the frozen context.

#### Scenario: Reviewer-confirmed supplier
- **WHEN** a supplier link is confirmed by a reviewer with cited evidence
- **THEN** `supplier_identity` references that link, its reviewer basis and its evidence

#### Scenario: Inspectable candidate trust
- **WHEN** a trustworthy candidate set is narrowed by a confirmed supplier and a structured item code
- **THEN** its trust basis lists the snapshot-completeness and canonical-item assumptions and both narrowing references

### Requirement: Decision-bound gate observations
Each rule version SHALL record the fixture-contract reading it implements for the required-field gate, unmatched PO references and repeated line keys. An observation whose expected result or code depends on an unrecorded owner decision SHALL be reported as decision-gated, SHALL NOT count as conformance evidence, and SHALL still be evaluated.

#### Scenario: Blank PO reference before the R1 decision
- **WHEN** an invoice has a confirmed supplier and blank PO and PO-line cells, and no R1 decision is recorded
- **THEN** `po_link` is `unable_to_evaluate` (`missing_po`), and the invoice and line `required_fields` observations are reported as gated

### Requirement: Result and reason-code precedence
A `fail` SHALL be proven only when every result-determining operand is known, trustworthy, exactly derived and attributable to the observation's scope. Precedence SHALL be, in order:
1. failed derivation of such an operand;
2. repeated line key;
3. proven fail;
4. `missing_required_field` for unknown known-value items;
5. adopted link and unmatched-PO exceptions;
6. other prerequisites;
7. pass.

Exceptions apply only when the rule version records them; otherwise affected keys are gated.

#### Scenario: Header conflict without a repeated line
- **WHEN** an invoice has conflicting `invoice_date` header values and no repeated line number
- **THEN** `record_structure` fails, invoice `required_fields` is `unable_to_evaluate` (`missing_required_field`), and line `required_fields` passes, under any S7b decision

#### Scenario: Ambiguous discrepancy
- **WHEN** two rows share line number 1 and their amounts disagree with their products, while line 2 has a unique key and a price mismatch
- **THEN** line 1's checks and the invoice total are `unable_to_evaluate`, not `fail`, and line 2's price check stays `fail`

### Requirement: Conditional repeated-line exception
Where the rule version records S7b as adopted, a `line_number` repeated within one invoice record SHALL make checks keyed to that line, or with result-determining operands from it, `unable_to_evaluate` with a null code. This takes precedence over `missing_required_field` at that key only. Checks independent of that key SHALL keep their results. The `repeated_line_number` finding SHALL stay open.

#### Scenario: Repeated line key without an S7b decision
- **WHEN** line number 1 repeats within one invoice and S7b is not recorded
- **THEN** `record_structure` fails (`repeated_line_number`), and line 1's `required_fields` code is reported as decision-gated

### Requirement: Exact decimal arithmetic
Each value SHALL be a signed integer coefficient with a non-negative scale, parsed from validated text without any decimal context or float. Rescaling down SHALL require a zero remainder. Sums, differences and comparisons SHALL first align operands to the larger scale. A product SHALL take the sum of the operand scales. Signs SHALL be preserved, and inputs SHALL never be rounded.

#### Scenario: Mixed-scale sum
- **WHEN** `1.2` and `0.003` are added
- **THEN** both are aligned to scale 3 and the exact result is `1.203`

#### Scenario: Negative variance and total
- **WHEN** an invoice price `95.0000` against a PO price `100.0000` for quantity `2` has its variance computed, and a `10.00` line has a `25.00` discount
- **THEN** the variance is exactly `-10` and the expected total is exactly `-15`, neither rounded nor taken as an absolute value

#### Scenario: Largest valid product
- **WHEN** quantity `999999999999.999` and unit price `999999999995.0001` are multiplied
- **THEN** the exact product is `999999999994999100000000.0049999`, and the expected line amount is `999999999994999100000000.00`

#### Scenario: Trailing zeros at the maxima
- **WHEN** quantity `999999999999.99900000` and price `999999999999.99990000` are multiplied
- **THEN** the result equals the product of the normalized values, with no precision failure

### Requirement: Domain-scale conversion
Each validated input SHALL be converted to its domain scale (quantity 3, price 4, money 2) by exact rescaling, up or down. Redundant trailing zeros SHALL be accepted. A nonzero discarded digit SHALL never be rounded; it indicates an input that violates its precondition, and the affected derivation fails. After conversion, every quantity × price product SHALL be at scale 7.

#### Scenario: Redundant zeros
- **WHEN** quantity `40.0000` and price `33.33330` are converted
- **THEN** they become `40` at scale 3 and `33.3333` at scale 4, as their equivalents `40` and `33.3333` would, and the expected line amount is `1333.33`

#### Scenario: Redundant zeros at the maximum
- **WHEN** quantity `999999999999.99900000` is converted
- **THEN** it becomes `999999999999.999` at scale 3, with no failure

#### Scenario: Meaningful excess digit
- **WHEN** a quantity `40.0001` reaches conversion despite input validation
- **THEN** the dependent derivation fails, and the value is not rounded to `40`

### Requirement: Single permitted rounding
The only rounding SHALL be the expected line amount: a nonnegative product at scale 7, rounded half up to scale 2. This rounding is ordinary behavior, not a failure. A negative or other-scale input to that rounding SHALL be treated as an unexpected arithmetic failure. Totals, variances and metrics SHALL NOT be rounded.

#### Scenario: Half-up at a boundary
- **WHEN** a line states 2.5 × 0.0500 = 0.13
- **THEN** the exact product `0.12500` rounds to `0.13`, `line_arithmetic` passes, and no processing failure occurs

### Requirement: Unexpected arithmetic failure
A failed derivation SHALL emit no value, and SHALL record a diagnostic that consumers inherit. A check whose result-determining operand is a failed derivation SHALL have `execution_state` `processing_failed`, a null result and a null issue category. Other checks SHALL keep their results. Missing or invalid source values SHALL remain prerequisite or input states.

#### Scenario: Failed required operand
- **WHEN** the expected line amount derivation fails for one line
- **THEN** that line's `line_arithmetic` is `processing_failed` with a null result, while unrelated checks complete normally

#### Scenario: Failed optional variance
- **WHEN** a price comparison of `95` against `100` completes and only its variance derivation fails
- **THEN** `unit_price_vs_po` stays `fail` with both operands

### Requirement: Metric omission
Metrics SHALL have no execution state or result. Each metric SHALL be emitted only when it is eligible and its own derivations succeeded. A failed derivation SHALL suppress only the metrics whose formulas consume it, and SHALL be recorded once per affected metric. A metric that is not emitted SHALL be not eligible, unavailable or computation failed, and SHALL never be read as zero.

#### Scenario: Failed variance beside a surviving quantity metric
- **WHEN** one confirmed line of 60 at invoice price 105 against PO price 100 and receipt limit 50 has only its variance derivation fail
- **THEN** both checks stay `fail`, unsupported quantity value 1050, invoice value 6300 and shortfall 10 are emitted, and only the variance omission is recorded

#### Scenario: Failed variance as the only metric
- **WHEN** a price comparison fails, no quantity metric is eligible, and the variance derivation fails
- **THEN** the price check stays `fail`, the variance omission is recorded, and invoice value is not emitted because it is not eligible

### Requirement: Exact accumulation and wire values
Demand, receipt and total sums SHALL be exact for any number of participants and in any order, with no batch-size cap. Derived values exceeding input capacities SHALL stay exact and SHALL NOT be reclassified as `out_of_range`. Wire values SHALL be canonical plain decimal text: sign preserved, no exponent, no trailing fractional zeros, and never `-0`. They SHALL be compared by value.

#### Scenario: Demand beyond quantity capacity
- **WHEN** two confirmed lines of quantity `999999999999.999` share one PO line
- **THEN** confirmed demand is exactly `1999999999999.998`, with no `out_of_range` finding

#### Scenario: Carry transitions
- **WHEN** 9, 10, 11, 999, 1000 or 1001 maximal quantities are summed, in any permutation
- **THEN** each sum equals the exact integer product of the count and the maximum

### Requirement: Shared result identity
Each shared PO-line check SHALL have one canonical identity, derived from the snapshot, context version, PO line, check type and rule version. That identity SHALL be independent of any case request. Per-case observations SHALL reference it and SHALL NOT create separate shared results.

#### Scenario: Two case requests in one context
- **WHEN** two participating cases are analysed by separate requests in the same frozen context
- **THEN** both reference one shared coverage result with the same identity, and each carries its own participant record

### Requirement: Shared PO-line observations
`receipt_coverage` and `po_quantity_ceiling` SHALL list every participating case and line with its demand class (confirmed, potential, repeated mapping or unbounded), validated quantity or null, and case-level result. They SHALL follow the contract's evaluation order with exact boundaries. A shortfall SHALL be one PO-line figure.

#### Scenario: Contending invoices
- **WHEN** three confirmed invoices of 30 units share a PO line with 80 eligible received and 100 ordered
- **THEN** coverage fails once with shortfall 10, each participant's case result is `fail`, and no date or ID order picks a winner

#### Scenario: Unconfirmed candidate line
- **WHEN** a confirmed demand of 40 and an unconfirmed candidate of 30 share 50 received units
- **THEN** coverage is `unable_to_evaluate`, with 30 potential demand on each trustworthy candidate PO line

#### Scenario: Repeated mapping contributes potential demand
- **WHEN** two lines of 20 on one invoice both map to one PO line that also carries 15 of confirmed demand and has 60 received
- **THEN** the PO line shows 40 of potential demand, the result is `pass` (55 ≤ 60), and the member lines' own coverage is `unable_to_evaluate`

#### Scenario: Trustworthy empty candidate set
- **WHEN** a confirmed supplier has no PO line with an invoice line's verified item
- **THEN** the line's `po_line_link` is `unable_to_evaluate`, its case is blocked, and no PO line is blocked by it

### Requirement: Typed findings
Findings SHALL carry typed payloads.
- **Field findings** name the scope, line key, field, raw text and codes.
- **Structure findings** name the conflicting field or repeated number, and every conflicting cell.
- **Reference key and relationship findings** name the record kind, key, columns, every conflicting row with its cells, affected PO lines and cases, and blocked checks.
- **Reference-field findings** name the record kind, key, field, raw text and blocked checks.

#### Scenario: Conflicting receipt rows
- **WHEN** two receipt rows share a receipt-line key but differ in received quantity
- **THEN** a batch `reference_key_conflict` finding cites both rows, coverage is `unable_to_evaluate` with a null limit, and neither value is chosen

#### Scenario: Unsupported PO currency
- **WHEN** a PO's currency is `EUR`
- **THEN** a batch `unsupported_currency` finding on that PO's currency field lists the affected PO lines and cases, and their price comparisons are `unable_to_evaluate`

### Requirement: Registry-wide duplicate detection
`duplicate_detection` SHALL compare each case with the complete declared registry, including rejected records. It SHALL use the same confirmed supplier and the exact, case-sensitive invoice number. Each candidate SHALL carry its identity, supplier, raw number, stated total and PO references as compared values. Uncertainty scopes SHALL yield `unable_to_evaluate`. Nothing SHALL be rejected automatically.

#### Scenario: Duplicate with different amount and PO
- **WHEN** two invoices share a confirmed supplier and invoice number but have totals 5500.00 and 6750.00 on different PO lines
- **THEN** both fail `possible_duplicate`, and each cites the other's total and PO line as compared values

#### Scenario: Case-only variant
- **WHEN** two invoices from one confirmed supplier differ only in the letter case of their numbers
- **THEN** both pass, documented as declared limitation L3, not as a safety claim

### Requirement: Named compared values
Every completed `pass` or `fail` comparison SHALL carry named exact compared values for its check type, and an explicit null for any unknown operand. Rule evaluation SHALL NOT produce or compare presentation strings.

#### Scenario: Supplier-mismatched PO
- **WHEN** an invoice's confirmed supplier differs from the supplier of the PO its `po_number` resolves to
- **THEN** `po_link` fails `po_supplier_mismatch`, with both supplier identities as compared values

### Requirement: Discrepancy metrics
Metrics SHALL be emitted only as follows. Price variance requires a failing price comparison with comparable USD currencies. Unsupported quantity value requires a failing coverage check with exactly one participant, which is confirmed. Shortfall requires a failing coverage check with all participating demand confirmed. Invoice value is emitted only when its own value is derived and another price or quantity metric is actually emitted on that line. Ceiling excess is never emitted.

#### Scenario: Price variance below display precision
- **WHEN** one unit is invoiced at `100.0001` against a PO price of `100.0000`
- **THEN** price variance is exactly `0.0001` and invoice value is `100.0001`

#### Scenario: Clean line
- **WHEN** a line's price and quantity checks all pass
- **THEN** no metric is emitted for that line

### Requirement: Required citations
Observations SHALL cite their required targets: both price cells for price checks; participant quantities and contributing receipts for coverage; the stated amounts for arithmetic. Each citation SHALL carry exact source text and resolve to a supplied reference. PDF-origin references SHALL pass through unchanged.

#### Scenario: Injected extractor value
- **WHEN** a field's extracted value differs from the printed text at its cited location
- **THEN** the citation keeps the printed text, and rule evaluation uses the extracted value without rewriting the citation

### Requirement: Derived provenance
Every derived value SHALL have a stable identity. It SHALL record its operation, snapshot, context version, rule version and contributing source or derived references, which SHALL resolve without cycles.

#### Scenario: Cyclic lineage
- **WHEN** a derived value lists itself, directly or transitively, among its inputs
- **THEN** result validation rejects the evaluation output

### Requirement: Rule versions
Every observation SHALL carry its rule version. The version SHALL change with any change to check semantics, the code catalogue, compared-value names, metric rules, decimal policy, test-design conventions or recorded owner decisions. Evaluation SHALL refuse a rule version it does not implement. A version with any unrecorded gating decision SHALL be provisional.

#### Scenario: Unknown rule version
- **WHEN** a request names a rule version the engine does not implement
- **THEN** evaluation fails before producing any observation

### Requirement: Closed codes and prerequisites
Codes SHALL come from a closed catalogue limited to the contract's fixture vocabulary, plus a separately listed processing diagnostic. That diagnostic SHALL remain provisional until its owner decision. An `unable_to_evaluate` result SHALL carry a code under the precedence order, and SHALL also carry a structured list of unavailable prerequisites from a closed vocabulary.

#### Scenario: Unknown quantity
- **WHEN** a line's quantity is `10.0001`, which exceeds scale 3
- **THEN** line `required_fields` is `unable_to_evaluate` (`missing_required_field`), and `line_arithmetic` is `unable_to_evaluate` with a null code and the quantity prerequisite listed

### Requirement: Issue subjects
Each issue SHALL have a category, a code and a subject key that is unique within its case and check type, and stable across unchanged reruns. The key SHALL encode the scope (invoice, logical line key, PO-line key or field) together with the code. Structure issues SHALL also carry their qualifier. Batch findings SHALL have snapshot-scoped identities by record kind, key and field. Scope content SHALL be the inspectable payload.

#### Scenario: Same field error on two lines
- **WHEN** quantity is malformed on lines 1 and 2 of one invoice
- **THEN** two issues exist, with distinct subject keys for line 1 and line 2

#### Scenario: Two PO-line shortfalls in one case
- **WHEN** one case's lines are short on two different PO lines
- **THEN** the case has two shortfall issues with distinct PO-line subjects, each referencing its own shared result

#### Scenario: Two repeated line numbers
- **WHEN** an invoice repeats line number 1 and line number 2
- **THEN** two `repeated_line_number` findings exist, one per number, and each line key has one observation per check, citing all of its rows

#### Scenario: Rerun with a new duplicate candidate
- **WHEN** a new candidate enters the registry and the case is re-evaluated
- **THEN** the subject key is unchanged, and the scope content differs

### Requirement: Path-separated conformance
Conformance SHALL be shown by snapshot tests on each batch's initial composition, using runtime inputs only and comparing by scoped key. CSV and controlled-PDF suites SHALL be reported separately. Controlled outputs SHALL NOT count as provider evidence. Real-provider paths SHALL be marked as handed off, not run. Gated keys SHALL be listed apart, per path.

#### Scenario: Gated keys present
- **WHEN** the suite runs before an owner decision on R1, S7a or S7b is recorded
- **THEN** every other key is compared strictly, gated keys are listed with observed and labeled values per path, and the rule version is not accepted

#### Scenario: Unverified item in a controlled batch
- **WHEN** the controlled batch with an unverified extracted item and a confirmed neighbour is evaluated
- **THEN** the neighbour's coverage is `unable_to_evaluate`, matching the rendered controlled labels

### Requirement: Conformance test boundaries
Snapshot tests SHALL be strict on structural invariants for every key, including gated keys. They SHALL NOT assert outcomes, display strings, extraction quality, replays or held-out material. A case introduced only by a later action step SHALL NOT be part of an initial composition. Changed-input tests SHALL assert recomputed rule output only.

#### Scenario: Code on a passing check
- **WHEN** a label or output gives a passing `required_fields` a non-null code
- **THEN** the comparator fails, even if that key is gated

#### Scenario: Changed frozen input
- **WHEN** a context is re-evaluated after one contending invoice is marked rejected in a new frozen snapshot
- **THEN** the test asserts only the recomputed rule output, without claiming staleness, rerun order or outcome behavior
