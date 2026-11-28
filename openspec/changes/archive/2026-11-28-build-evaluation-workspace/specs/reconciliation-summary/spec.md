## MODIFIED Requirements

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

