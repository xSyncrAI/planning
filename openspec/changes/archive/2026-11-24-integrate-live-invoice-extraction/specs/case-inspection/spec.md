## ADDED Requirements

### Requirement: Honest PDF extraction inspection
Authorized existing case inspection SHALL distinguish queued/running extraction, completed interpretation with field blockers, processing failure and accepted reconciliation. Unknown PDF fields SHALL remain unknown until guarded acceptance. Bounded metadata SHALL identify actual provider/model/parser/prompt versions and available usage without credentials, paths or raw provider responses.

#### Scenario: Pending PDF case
- **WHEN** a reader opens a PDF case after Start analysis but before extraction acceptance
- **THEN** inspection shows stable case/line identity, pending processing and unknown business fields without invented amounts, supplier names or successful checks

#### Scenario: Missing field or provider outage
- **WHEN** extraction completes with a missing required field or fails due to provider unavailability
- **THEN** existing inspection shows the distinct blocker or processing failure with no false completion or clearance

### Requirement: PDF values retain exact provenance
Accepted PDF values SHALL expose exact original text, independently validated page/region references and scoped original-document links through existing inspection. Effective corrections SHALL remain distinguishable from original extraction. Extraction results SHALL NOT bypass current evidence authorization or replace newer case state.

#### Scenario: Inspect extracted invoice amount
- **WHEN** an authorized reader follows an accepted PDF amount citation
- **THEN** its text and page/location resolve to the immutable authorized source without falsely attributing corrected text to the PDF

#### Scenario: Revoked evidence access
- **WHEN** retained extraction is inspected after source access is revoked
- **THEN** case history remains safely inspectable under current case authority while original-content access is independently denied
