# Spec Delta

## MODIFIED Requirements

### Requirement: Workspace destinations
The shell SHALL identify the product as xSyncrAI and provide Overview (`/overview`), Review queue (`/review`), Batches (`/batches`), Client requests (`/clients`), Evidence library (`/evidence`), and Evaluation (`/evaluation`). After session and active-membership validation, each destination SHALL have a distinct heading. Batches and Evidence library SHALL provide the delivered intake workspace, including /batches/{batch_id}; Review queue SHALL provide scoped case discovery and /review/{case_id} read-only inspection; Overview SHALL provide authorized operational summaries and queue drill-downs; remaining destinations SHALL identify unfinished business functionality until delivered by their owning stories.

#### Scenario: Open the application root
- **WHEN** a user opens `/`
- **THEN** a validated owner with active membership reaches `/overview` inside the shell; a signed-out visitor reaches `/login`, and uncertain session state shows loading/error without private content

#### Scenario: Select a destination
- **WHEN** a user activates any workspace navigation link
- **THEN** a currently validated owner reaches that destination, and its URL, heading and current navigation link agree visually and programmatically

#### Scenario: Delivered intake destinations
- **WHEN** a validated reader opens /batches, /batches/{batch_id} or /evidence
- **THEN** persisted scoped intake content replaces placeholders and direct links, refresh and history retain session gating

#### Scenario: Delivered review destinations
- **WHEN** a validated reader opens /review or /review/{case_id}
- **THEN** the persisted scoped queue or read-only case header replaces the placeholder, the Review queue navigation remains current and direct links, refresh and history retain session gating

#### Scenario: Delivered Overview
- **WHEN** a validated reader opens or refreshes /overview
- **THEN** the real organization summary replaces its placeholder, Overview navigation remains current and session checks still gate private content

### Requirement: Honest scaffold presentation
The shell SHALL distinguish delivered account/intake capabilities from unfinished business functionality. Business placeholders SHALL NOT invent metrics, outcomes, identity, or successful business actions, nor imply uploads, approvals, or reconciliation work. Development connectivity SHALL remain available at public /diagnostics and SHALL NOT appear as business Overview content; only a validated response for the current submission SHALL support diagnostic success, never business completion or general service readiness.

#### Scenario: Inspect placeholder pages
- **WHEN** a user visits any destination before business features are implemented
- **THEN** the page describes its planned purpose and unavailable functionality without fabricated results; real account context is separately session-validated, and delivered Overview values come only from authorized operational reads

#### Scenario: Diagnostic does not complete the product
- **WHEN** the Development connectivity panel at /diagnostics displays a successful result
- **THEN** it claims only the verified diagnostic round trip and establishes neither authentication, business completion nor general dependency readiness; /overview remains a separately authorized operational page

#### Scenario: Finalized intake is not reconciliation
- **WHEN** a batch finalization receipt is displayed
- **THEN** ready identifies intake completion only, with no invented cases, analysis, clearance or payment authority
