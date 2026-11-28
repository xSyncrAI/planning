# evaluation-workspace Specification

## Purpose

Provide an accessible evaluation workspace that presents genuine published measurements with their sample context, uncertainty and failure breakdowns.

## Requirements

### Requirement: Evaluation layout and navigation
The protected Evaluation route SHALL follow the mock Quality / Evaluation heading, six-card information hierarchy and future-evaluation note using the current application theme. It SHALL support responsive keyboard-accessible run selection and display dataset, run, time, path, stage, sample sizes and independence limitations for the selected report.

#### Scenario: Narrow screen
- **WHEN** the page is viewed at 390px width
- **THEN** cards, selectors and breakdowns remain usable without page-level horizontal overflow

### Requirement: Honest availability presentation
The page SHALL distinguish loading, no publication, unmeasured, undefined, measured zero and request failure. Unmeasured values SHALL show Not evaluated with a reason; undefined values SHALL explain the absent denominator. Failed requests SHALL offer retry without displaying zero or obsolete report data as current success.

#### Scenario: Measured zero unsafe clears
- **WHEN** a valid report has zero unsafe clears and a positive denominator
- **THEN** the page shows zero with its numerator and denominator rather than Not evaluated

### Requirement: Metric context and failure detail
The page SHALL show per-exception precision/recall and failure counts with counting units, denominators, path and stage context. It SHALL separately present extraction correctness, supported source linkage, localization availability/accuracy, structured-output validity and reliability where reported, retaining unavailable entries. It SHALL identify the small synthetic cohort limitation and exclude payment-authority claims.

#### Scenario: Localization unavailable
- **WHEN** the provider supplies no field boxes
- **THEN** localization is unavailable while supported source linkage retains its independently measured status

### Requirement: Operational activity separation
The Review actions card SHALL identify operational review activity separately from evaluation quality. If a matching authoritative activity count is unavailable, it SHALL show unavailable rather than infer browser-session actions or count current outcomes as historical decisions. Future grouping and policy-learning measures SHALL remain labeled future scope.

#### Scenario: No review activity API
- **WHEN** the report and operational APIs do not supply an authoritative review-action count
- **THEN** the card shows unavailable without inventing a count

### Requirement: Context-safe data lifecycle
The page SHALL clear private content on organization change, session invalidation or lost membership, cancel obsolete requests and ignore late responses. Run/path/stage selections SHALL be validated against the selected organization report; navigation and reload SHALL restore valid URL selections or show a safe unavailable state.

#### Scenario: Late foreign organization response
- **WHEN** the user changes organization while a report request is pending
- **THEN** the previous response cannot populate the new organization's page
