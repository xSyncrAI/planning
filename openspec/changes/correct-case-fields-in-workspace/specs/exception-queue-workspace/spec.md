## ADDED Requirements

### Requirement: Owner field correction from current case evidence

The case workspace SHALL let an authorized owner explicitly submit one supported invoice field correction with a selected direct source citation, a nonblank rationale and expected case version. Non-owners SHALL NOT receive write controls. Supported fields SHALL be PO number, invoice total, line PO number, quantity, unit price and line amount. Exact raw text and explicit null SHALL be preserved for server validation; the browser SHALL NOT recalculate amounts or confirm evidence links.

#### Scenario: Review and save a cited field change
- **WHEN** an owner selects a current field, a direct source citation and a rationale
- **THEN** the UI shows a review step before any correction POST
- **AND** the picker and review show the cited value, and line citations are restricted to the selected source row
- **AND** it discloses batch-wide staleness and absence of automatic recalculation, rerun or business approval
- **AND** only explicit save sends the version-bound command with a fresh CSRF proof

#### Scenario: Uncertain correction response
- **WHEN** a dispatched correction has no validated success or definite rejection
- **THEN** the UI SHALL NOT claim success or create a replacement command silently
- **AND** an explicit retry reuses the identical original body/key with fresh proof
- **AND** no automatic retry is dispatched

#### Scenario: Case or authority changes
- **WHEN** read context, owner authority or mounted session/case scope changes
- **THEN** stale reads and writes SHALL NOT populate a new scope
- **AND** access/version failures require an explicit fresh case read

#### Scenario: Recorded success or no-op
- **WHEN** the response is a validated receipt for the requested case
- **THEN** the UI distinguishes a material correction from a no-op
- **AND** it requires a fresh case read before another edit, without claiming new analysis or clearance

#### Scenario: Reject an unrelated source
- **WHEN** a fresh field correction sends a citation from another invoice, another field, or another row for a line edit
- **THEN** the backend returns a validation error without recording a correction or advancing versions
- **AND** an invoice with no eligible cell has no selectable evidence for that field
