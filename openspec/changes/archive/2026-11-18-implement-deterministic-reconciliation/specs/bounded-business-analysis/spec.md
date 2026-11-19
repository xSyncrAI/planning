# Spec Delta

## ADDED Requirements

### Requirement: Verified batch reconciliation snapshot
Reconciliation SHALL consume a closed, versioned immutable batch snapshot with an explicit invoice registry, rejection state and completeness declaration. Every entry SHALL correlate verified extraction and deterministic matching evidence to organization, batch, case, request and revisions. Conflicting reference snapshots, duplicate case entries and evaluation metadata SHALL be rejected. Local completeness assertions SHALL NOT establish production authority.

#### Scenario: Tampered matching
- **WHEN** a supplied link, candidate set or effective value differs from evidence replay
- **THEN** reconciliation rejects completion rather than accepting the serialized assertion

#### Scenario: Incomplete registry
- **WHEN** the registry is explicitly incomplete
- **THEN** shared demand and duplicate checks cannot pass from an assumption that omitted invoices contribute nothing, while independent invoice arithmetic still executes

### Requirement: Versioned reconciliation observations
Checks SHALL identify immutable Business Pack and rule versions, type, scope, participants, execution state, result, issue categories, compared exact values, tolerance and applicability basis. Completed checks SHALL have pass, fail, unable_to_evaluate or explicit policy not_applicable results; incomplete checks SHALL have no result. Fixture-v0.1 SHALL declare no not_applicable checks. Unknown rule versions SHALL be rejected.

#### Scenario: Missing PO
- **WHEN** invoice arithmetic is supported but the PO is unresolved
- **THEN** arithmetic executes and dependent PO checks complete as unable_to_evaluate with explicit reasons

#### Scenario: Interrupted execution
- **WHEN** execution fails before final validation
- **THEN** no completed result is emitted and no unexecuted check is presented as pass

### Requirement: Reconciliation prerequisite and unsupported checks
Reconciliation SHALL execute fixture-v0.1 section 10 checks for structure, input validation, required fields, currency, supplier/PO/line links and unit compatibility. Known unsupported conditions SHALL fail the detecting check with an unsupported category; dependent checks SHALL be unable_to_evaluate. Independent sufficiently supported checks SHALL execute. Original findings and correction or confirmation lineage SHALL remain inspectable.

#### Scenario: Unit conversion unsupported
- **WHEN** a confirmed line invoices BOX against an EA PO line
- **THEN** unit compatibility fails as unsupported, dependent price and quantity checks cannot treat the units as equal, and invoice-internal arithmetic remains evaluable

#### Scenario: Unsupported PO currency
- **WHEN** the PO currency is EUR and the invoice currency is USD
- **THEN** currency support retains the unsupported reference finding, price comparison is unable_to_evaluate, and supported quantity checks remain independent

### Requirement: Exact invoice arithmetic and price comparison
Rules SHALL use exact decimals, fixture-v0.1 zero tolerances and sufficient precision for bounded sums and products. Line arithmetic SHALL round quantity times unit price to two decimals using ROUND_HALF_UP. Invoice total arithmetic SHALL sum stated line amounts plus tax and shipping minus discount. Unit price comparison SHALL require confirmed links, compatible units and known USD currencies. Missing amounts SHALL NOT default to zero.

#### Scenario: Rounding each line
- **WHEN** two lines each contain quantity 2.5 and price 0.0500 with stated amounts 0.13
- **THEN** both line checks pass and their stated sum is 0.26 rather than a once-rounded 0.25

#### Scenario: Offsetting line errors
- **WHEN** expected line amounts 200 and 50 are stated as 210 and 40 and the stated invoice total is 250
- **THEN** both line checks fail while invoice total arithmetic passes

#### Scenario: Exact price boundary
- **WHEN** invoice price 100.0001 is compared with PO price 100.0000 under the fixture rule version
- **THEN** price comparison fails without rounding away the difference

### Requirement: Shared cumulative quantity checks
Receipt coverage and PO ceilings SHALL compare shared PO-line demand against trustworthy eligible receipt sums and ordered quantity respectively. Logical receipt keys SHALL count once. Rejected records SHALL be excluded from demand. Confirmed, potential and unbounded demand SHALL follow fixture-v0.1 sections 12.3–12.6. Checks SHALL NOT allocate or reserve quantities or sum potential demand across candidate PO lines.

#### Scenario: Cumulative invoices
- **WHEN** two active confirmed 40-unit invoices share 50 eligible received units
- **THEN** one shared coverage check fails with an exact 30-unit shortfall, both participants and contributing evidence; neither case receives a separate 30-unit exposure

#### Scenario: Coverage differs from ceiling
- **WHEN** confirmed demand is 80, received quantity is 80 and ordered quantity is 60
- **THEN** coverage passes and the independent PO ceiling fails by 20

#### Scenario: Repeated mapping
- **WHEN** two lines of one invoice map to the same PO line
- **THEN** they retain an unsupported repeated-mapping finding, their supported summed quantity contributes once as potential demand, and their own coverage remains unable_to_evaluate

### Requirement: Quantity uncertainty evaluation precedence
For each shared quantity check, an untrustworthy limit SHALL yield unable_to_evaluate. Otherwise confirmed demand exceeding the limit SHALL fail before demand uncertainty is considered. Remaining scoped unbounded demand SHALL yield unable_to_evaluate; confirmed plus potential demand within the limit SHALL pass; other cases SHALL be unable_to_evaluate. Trustworthy empty candidates SHALL affect no PO line, while unknown candidates SHALL retain batch uncertainty.

#### Scenario: Potential demand straddles the limit
- **WHEN** confirmed demand is 40 and potential demand is 30
- **THEN** limits 100, 50 and 35 yield pass, unable_to_evaluate and fail respectively

#### Scenario: Conflicted receipt key
- **WHEN** receipt-key conflicts make the receipt limit untrustworthy
- **THEN** coverage is unable_to_evaluate even if visible demand exceeds visible receipt values

#### Scenario: Unknown quantity with bounded candidates
- **WHEN** a line has unknown quantity and trustworthy candidates on two PO lines
- **THEN** it contributes no numeric zero and blocks otherwise unproven quantity checks on those lines; proven failures survive

### Requirement: Frozen registry duplicate detection
Duplicate detection SHALL compare confirmed supplier and exact case-sensitive invoice number across the declared registry, including rejected records. Amount or PO differences SHALL NOT exclude candidates. A detected candidate SHALL retain possible_duplicate despite other uncertainty. Without a detected candidate, uncertainty SHALL follow fixture-v0.1 section 13 supplier, invoice-number or batch scope. Detection SHALL NOT reject records or apply reviewer dispositions.

#### Scenario: Different amounts and rejected counterpart
- **WHEN** two records share confirmed supplier and exact invoice number but differ in amount and PO, and one is rejected
- **THEN** both retain duplicate-candidate observations and only the active record participates in quantity demand

#### Scenario: Partial identity
- **WHEN** a registry entry has a confirmed supplier and unknown invoice number
- **THEN** other cases of that supplier without proven duplicate candidates receive unable_to_evaluate, while unrelated known suppliers are unaffected

### Requirement: Reconciliation derived provenance
Every accepted comparison and metric SHALL resolve to verified source, correction, confirmation or acyclic derived references within the frozen context. Shared checks SHALL have one stable identity per context, PO line and check type with participating cases and lines. Metrics SHALL preserve exact decimal values and SHALL NOT add overlapping price and quantity exposures or multiply shared shortfalls across cases.

#### Scenario: Invented or cyclic lineage
- **WHEN** a completed result contains a foreign citation, missing participant or cyclic derived reference
- **THEN** final validation rejects completion

#### Scenario: Overlapping metrics
- **WHEN** price variance and unsupported quantity value overlap on the same units
- **THEN** each metric retains its own basis and the result emits no combined exposure total

### Requirement: Standalone reconciliation verification boundary
A bounded credential-free command SHALL emit one validated reconciliation result or a sanitized nonzero failure without application writes or provider calls. It SHALL retain explicit limits, versions, blockers and false production eligibility. Existing diagnostic, skeleton, extraction and matching commands SHALL remain compatible. Offline fixture verification SHALL keep labels outside runtime input and SHALL NOT claim production or held-out acceptance.

#### Scenario: Synthetic walkthrough
- **WHEN** the documented batch example runs without services or provider configuration
- **THEN** it emits correlated versioned checks with zero provider attempts and false production eligibility

#### Scenario: Resource limit
- **WHEN** input, candidate edges or execution exceeds a declared bound
- **THEN** processing fails explicitly without truncation, completed stdout or uncontrolled parser work
