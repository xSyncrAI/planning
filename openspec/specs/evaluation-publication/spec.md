# evaluation-publication Specification

## Purpose

Publish bounded evaluation aggregates for authorized readers while preserving the isolation of sealed ground truth and runtime services.

## Requirements

### Requirement: Privileged immutable publication
Publication SHALL require a dedicated non-runtime publisher authority, validate the entire report atomically and persist immutable organization-scoped reports. An identical run identity and content SHALL be idempotent; conflicting content SHALL be rejected. Browser and workflow credentials SHALL NOT publish or modify reports.

#### Scenario: Conflicting retry
- **WHEN** the same organization and run identity are published with changed content
- **THEN** publication fails without replacing the accepted report

#### Scenario: Runtime publisher attempt
- **WHEN** an application or workflow service attempts to insert or alter a publication
- **THEN** database authority denies the operation

### Requirement: Allowlisted aggregate contents
Reports SHALL accept only bounded typed aggregate fields and enumerated categories. They SHALL exclude labels, per-case expected outcomes, manifests, seeds, private paths, source text, secrets and arbitrary diagnostics. Runtime read authority SHALL NOT gain access to restricted evaluation storage.

#### Scenario: Private field included
- **WHEN** publication contains an unknown field, nested expected outcome or free-text diagnostic
- **THEN** validation rejects the complete report before persistence

### Requirement: Report identity and provenance
Reports SHALL identify schema version, dataset version, evaluation run, organization, publication time, execution time, software and policy versions, provider/model mode, cohort independence status and limitations. Only frozen independent held-out reports SHALL be presented as held-out measurements; development and compromised cohorts SHALL remain explicitly labeled.

#### Scenario: Development demonstration
- **WHEN** a development report is published to verify the page
- **THEN** it is labeled development and cannot establish held-out acceptance

### Requirement: Explicit sample and metric semantics
Reports SHALL carry case, family, batch, path and execution sample counts and scoped metric entries with units, status, numerator, denominator and value. Status SHALL distinguish measured, unmeasured and undefined. Measured zero SHALL remain zero; undefined and unmeasured values SHALL be null with enumerated reasons. Invalid counts, nonfinite values and inconsistent ratios SHALL be rejected.

#### Scenario: No auto-clears
- **WHEN** the auto-clear denominator is zero
- **THEN** unsafe auto-clear rate is undefined and unsafe cases over ground-truth review-required cases is reported independently

### Requirement: Breakdown and denominator preservation
Reports SHALL separate CSV/PDF paths, initial and action stages, business exception categories, structure issues, unsupported controls and recovery suites. Processing errors, extraction failures and abstentions SHALL remain in end-to-end denominators. Shared checks SHALL count once at their declared scope; paired agreement SHALL NOT be labeled accuracy.

#### Scenario: Failed PDF path
- **WHEN** a PDF execution fails extraction
- **THEN** its failure is included in the PDF sample denominator and aggregate failure breakdown

### Requirement: Authorized bounded discovery
Run discovery and report reads SHALL require current owner, reviewer or viewer membership in the requested organization, use bounded pagination and one consistent read snapshot, and return no-store responses. Foreign and unknown identifiers SHALL be indistinguishable. Invalid queries SHALL fail validation; persistence failure SHALL return safe unavailability rather than empty success.

#### Scenario: Revoked membership
- **WHEN** membership is revoked before the next report read
- **THEN** access is denied even if the reader previously viewed that report

#### Scenario: Empty discovery
- **WHEN** an authorized organization has no published reports
- **THEN** discovery returns an empty collection without fabricated metrics
