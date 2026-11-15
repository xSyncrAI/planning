# Spec Delta

## MODIFIED Requirements

### Requirement: Workspace destinations
The shell SHALL identify the product as xSyncrAI and provide Overview (`/overview`), Review queue (`/review`), Batches (`/batches`), Client requests (`/clients`), Evidence library (`/evidence`), and Evaluation (`/evaluation`). After session and active-membership validation, each destination SHALL have a distinct heading. Batches and Evidence library SHALL provide the delivered intake workspace, including /batches/{batch_id}; Review queue SHALL provide scoped case discovery and /review/{case_id} read-only inspection; remaining destinations SHALL identify unfinished business functionality until delivered by their owning stories.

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

