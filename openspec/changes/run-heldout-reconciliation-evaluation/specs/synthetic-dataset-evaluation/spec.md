# Spec Delta

## ADDED Requirements

### Requirement: Frozen evaluator run configuration
Each evaluation run SHALL freeze its cohort commitment, software and policy identities, provider/model modes, supported settings, retry and timeout limits, repetition policy, cost ceiling and scoring version before execution. Held-out execution SHALL require successful seal verification and development rehearsal. Changes after dispatch SHALL require a new run identity.

#### Scenario: Changed configuration on resume
- **WHEN** an operator resumes a run with a different policy or model setting
- **THEN** execution is refused under the old identity and previous observations remain retained

#### Scenario: Invalid seal
- **WHEN** seal verification fails before dispatch
- **THEN** no runtime input or provider request is submitted

### Requirement: Evaluator boundary and private evidence
The evaluator SHALL retain label mappings, detailed scores and run evidence outside runtime mounts and repository outputs with owner-only access. Runtime SHALL receive only operational evidence and authorized commands. Public output SHALL contain only allowlisted aggregates and redacted status. Held-out inspection for tuning SHALL mark the cohort compromised.

#### Scenario: Operational submission
- **WHEN** a sealed batch is submitted
- **THEN** its upload contains only planned runtime files and opaque operational identities, with no label, manifest, seed or expected outcome

#### Scenario: Failure diagnostics
- **WHEN** an evaluator operation fails with a private path or source value in its exception
- **THEN** console output excludes that detail and restricted evidence retains the diagnosable failure

### Requirement: Complete application execution ledger
The evaluator SHALL map every planned case/path to runtime document, record, case, snapshot and accepted run identities or an explicit terminal failure. It SHALL execute intake, finalization and durable analysis through application interfaces. Setup analyses, retries and action reruns SHALL be separately recorded; missing or ambiguous mappings SHALL fail closed rather than silently reduce denominators.

#### Scenario: Extraction creates no case
- **WHEN** an admitted PDF fails before case production
- **THEN** the planned execution remains an extraction failure in end-to-end accounting

#### Scenario: Wrong accepted run
- **WHEN** a collected result belongs to an earlier snapshot
- **THEN** it cannot be scored as the current execution's accepted outcome

### Requirement: Versioned action replay evidence
Each declared action sequence SHALL start from its own initial accepted state and use authorized versioned correction, link, decision and rerun interfaces. Every step SHALL record observed state for all affected cases, including stale cases. Injected extractor outputs SHALL run only in an isolated recovery profile and SHALL be excluded from real-provider accuracy.

#### Scenario: Retained duplicate
- **WHEN** a replay rejects one duplicate and reruns the retained case
- **THEN** rejection, rerun and explicit retained-case resolution are recorded as separate steps without inferring resolution from the rerun

#### Scenario: Independent replay
- **WHEN** a second action sequence shares a logical batch with a prior sequence
- **THEN** it begins from a fresh declared initial accepted state rather than the prior sequence's mutated state

#### Scenario: Approved development supplier-confirmation limitation
- **WHEN** development AS08 requires supplier confirmation that the current API does not support without a matching non-null invoice supplier ID
- **THEN** AS08 and dependent AS09 remain explicitly unavailable with their original planned identities and reason `supplier_confirmation_required`, without changing the production API or asserting genuine held-out acceptance

### Requirement: Independent correctness scoring
Scoring SHALL compare actual values, exact links and candidate sets, checks, issues and outcomes against the frozen independently authored oracle. The evaluator SHALL NOT derive expected results using runtime reconciliation or matching logic. Business precision and recall SHALL report true positives, false positives and false negatives by category and scope; unsupported and structural issues SHALL remain separate.

#### Scenario: Additional candidate
- **WHEN** runtime returns the expected match plus an unsupported extra candidate
- **THEN** exact candidate-set correctness fails even though the expected candidate appears

#### Scenario: Shared shortage
- **WHEN** two cases reference one shared shortage finding
- **THEN** check-level scoring counts its execution/path/snapshot/PO-line/check key once and separately records each case's exception participation

### Requirement: Explicit safety and traceability measurement
The evaluator SHALL report unsafe auto-clear counts over both actual auto-clears and ground-truth review-required cases. It SHALL measure source-text support separately from value correctness and localization. Missing required citations SHALL be traceability failures; missing provider boxes SHALL remain unavailable. Failure and abstention observations SHALL not become correct values or safe clearances.

#### Scenario: No actual clearances
- **WHEN** runtime auto-clears zero cases
- **THEN** unsafe-auto-clear rate is undefined and unsafe-over-review-required remains separately reported with its denominator

#### Scenario: Correct value with unrelated citation
- **WHEN** an extracted value matches the oracle but cited source text does not support it
- **THEN** value correctness passes and supported source linkage fails

### Requirement: Operational reliability measurement
Runs SHALL measure elapsed time from analysis admission to terminal accepted outcome or failure, execution and provider attempts, retries and structured-output validity. Planned failure-isolation probes SHALL record affected and unaffected work with explicit denominators. Timeouts and exhausted budgets SHALL remain terminal accounting outcomes. Development recovery evidence SHALL not be relabeled held-out reliability.

#### Scenario: Failed provider alongside valid work
- **WHEN** an isolated failure probe exhausts provider retries for one execution
- **THEN** that failure and the independently observed completion or failure of unaffected work are recorded without replacing valid deterministic findings

#### Scenario: Budget exhaustion
- **WHEN** the remaining reservation cannot cover another permitted call
- **THEN** no call is dispatched and every remaining planned execution is retained as unexecuted or abstained with its private reason

### Requirement: Auditable aggregate production and publication
The evaluator SHALL produce evaluation-v1 reports from retained observations using explicit path, stage, suite and counting units. Only verified frozen independent runs SHALL claim held-out independence. Incomplete runs SHALL retain coverage limitations. Publication SHALL use the existing dedicated publisher, preserve immutable retry semantics and verify authorized readback without exposing per-case evidence.

#### Scenario: Aggregate rebuild
- **WHEN** the same frozen observations are scored again with the same scoring version
- **THEN** metric contents and report identity reproduce without new service or model calls

#### Scenario: Quality defect
- **WHEN** a complete run measures an unsafe clearance or incorrect exception
- **THEN** the measured defect remains publishable as a result, and completion evidence distinguishes measurement completion from product quality approval

#### Scenario: Development rehearsal
- **WHEN** a rehearsal report is published
- **THEN** it is labeled development and cannot satisfy the story's independent held-out execution requirement
