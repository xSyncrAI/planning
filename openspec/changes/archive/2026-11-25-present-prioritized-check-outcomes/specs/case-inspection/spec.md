# Spec Delta

## ADDED Requirements

### Requirement: Case-wide reported check cohort
Prioritized check reads SHALL report exact totals for distinct checks associated with the selected case and accepted analysis, including shared checks once per case. The applicable denominator SHALL exclude explicit not-applicable checks and include reported pending, failed and unsupported checks. It SHALL describe reported coverage, not assert that every possible rule ran. Missing cohort coverage SHALL remain unavailable.

#### Scenario: Mixed reported results
- **WHEN** a case reports three passes, one failed check with an applicable human resolution, two unresolved failures, one pending check and one not-applicable check
- **THEN** the summary reports three of seven applicable reported checks passed, one human-resolved and one separately excluded not-applicable check, independent of page size

#### Scenario: Empty or unavailable cohort
- **WHEN** no analysis exists, no checks were reported or a complete cohort cannot be established
- **THEN** the UI explains the specific absence or unavailable denominator and never claims all checks passed or substitutes seven sample checks

### Requirement: Globally prioritized bounded check reads
The application SHALL provide bounded prioritized check pages ordered across the entire reported cohort by review-needed, not evaluated, human-resolved and passed, with deterministic identity tie-breakers. Explicit not-applicable items SHALL follow these groups with separate labeling. Totals and rows SHALL share one authorized snapshot. Continuations SHALL bind organization, case, analysis, input revision and resolution observation.

#### Scenario: Attention beyond an old page boundary
- **WHEN** a failed check occurred after many passing checks in the recorded explanation order
- **THEN** it precedes passing checks in prioritized pages without requiring the browser to fetch the full collection

#### Scenario: Concurrent decision or acceptance
- **WHEN** a decision, correction or accepted analysis change invalidates a continuation's observation
- **THEN** the API returns a version conflict instead of mixing observations, and the UI offers refresh without retaining misleading current totals

### Requirement: Proven check-specific human resolution
Human-resolved presentation SHALL require server-proven current applicability of an explicit resolution to the individual completed failed business check. The recorded deterministic result SHALL remain visible and unchanged. Resolution SHALL NOT increase pass counts. Unknown, changed or unprovable applicability SHALL NOT establish resolution; rejection, request-information and case-level status SHALL NOT imply check resolution.

#### Scenario: Partially resolved case
- **WHEN** a decision resolves one of two business discrepancies
- **THEN** only the covered check receives a human-resolved badge and receipt link, the other remains review-needed and deterministic pass totals are unchanged

#### Scenario: Changed basis or stale analysis
- **WHEN** evidence changes or analysis becomes stale
- **THEN** prior resolution remains inspectable in history but cannot supply current human-resolution authority to the changed or historical check projection

### Requirement: Honest execution and result presentation
Only completed deterministic pass results SHALL count as passed. Pending, not-run, processing-failed, unable-to-evaluate, unsupported and unknown states SHALL retain explanatory not-evaluated presentation. Not-applicable results SHALL be explicitly labeled and excluded from the applicable denominator. Check presentation SHALL NOT infer outcomes from prose, mock issue types or case status.

#### Scenario: Pending or failed execution
- **WHEN** a reported check has no completed business result
- **THEN** its card identifies the actual execution limitation and does not display a pass or completed discrepancy

#### Scenario: Missing explanation
- **WHEN** a reported check has structured values but no explanation
- **THEN** the check remains in the cohort with explicit explanation unavailability and no fabricated narrative or citations

### Requirement: Accessible reusable outcome cards
The case workspace SHALL present compact cards with text badges and distinct icons and semantic accents for review-needed, not evaluated, human-resolved and passed. It SHALL preserve exact comparisons, readable explanations, scoped provenance/source access, existing history links and stale-analysis indications. Controls SHALL support keyboard and screen-reader use, visible focus, adequate contrast, long content and narrow layouts without relying on color alone.

#### Scenario: Long comparison at narrow width
- **WHEN** a reader inspects long exact values and explanation text on a narrow screen
- **THEN** content remains readable, overflow is contained and technical/source controls remain keyboard accessible

#### Scenario: Historical accepted result
- **WHEN** accepted findings are stale
- **THEN** the cards and totals are labeled historical and cannot imply current clearance or payment authority

### Requirement: Additive outcome inspection compatibility
Prioritized reads SHALL publish versioned contracts and retain existing checks, explanation and history consumers. Every page SHALL reauthorize current membership and expose only scoped safe data. Dependency failure SHALL return explicit unavailability. Reading SHALL create no decisions, corrections, runs, business outcomes or provider calls. Reconciliation clearance SHALL remain distinct from payment authority.

#### Scenario: Access revoked or service unavailable
- **WHEN** access is revoked or a required projection dependency fails
- **THEN** the UI clears invalid scoped results or displays explicit unavailability without fabricated zero totals or successful empty results

#### Scenario: Existing review controls
- **WHEN** the new presentation is integrated into the case workspace
- **THEN** existing correction, rerun, decision and history flows retain their established ownership and behavior without duplicate actions
