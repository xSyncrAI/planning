# Spec Delta

## MODIFIED Requirements

### Requirement: Supplier email format
v0.1 SHALL support RFC 5322 single-part `text/plain` UTF-8 EML messages with `From`, `Date`, and `Message-ID`, and optional `To` and `Subject`, without HTML or attachments. Header metadata SHALL be unauthenticated and SHALL NOT confer identity or authority. TXT SHALL be an unsupported saved-email layout both in fixture v0.1 and in the initial product normalization adapter, as decided in story 024.

#### Scenario: Supplier pricing email
- **WHEN** an EML from a supplier domain announces a new unit price
- **THEN** it is linkable context evidence but does not authorize a price change

#### Scenario: TXT in fixture v0.1
- **WHEN** a TXT file is uploaded in a fixture batch
- **THEN** fixture v0.1 records an explicit unsupported-layout result rather than parsed evidence, matching the initial product adapter decision

#### Scenario: Product TXT normalization
- **WHEN** an admitted TXT file passes security validation in the initial product adapter version
- **THEN** normalization reports `unsupported_layout` without treating TXT as EML or changing its security-validation result
