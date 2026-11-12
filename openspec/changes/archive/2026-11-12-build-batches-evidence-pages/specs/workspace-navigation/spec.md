# Workspace navigation delta

## MODIFIED Requirements

### Requirement: Workspace destinations
The shell SHALL identify the product as xSyncrAI and provide Overview (`/overview`), Review queue (`/review`), Batches (`/batches`), Client requests (`/clients`), Evidence library (`/evidence`), and Evaluation (`/evaluation`). After session and active-membership validation, each destination SHALL have a distinct heading. Batches and Evidence library SHALL provide the delivered intake workspace, including /batches/{batch_id}; other destinations SHALL identify their unfinished business functionality until delivered by their owning stories.

#### Scenario: Open the application root
- **WHEN** a user opens `/`
- **THEN** a validated owner with active membership reaches `/overview` inside the shell; a signed-out visitor reaches `/login`, and uncertain session state shows loading/error without private content

#### Scenario: Select a destination
- **WHEN** a user activates any workspace navigation link
- **THEN** a currently validated owner reaches that destination, and its URL, heading and current navigation link agree visually and programmatically

#### Scenario: Delivered intake destinations
- **WHEN** a validated reader opens /batches, /batches/{batch_id} or /evidence
- **THEN** persisted scoped intake content replaces placeholders and direct links, refresh and history retain session gating

### Requirement: Honest scaffold presentation
The shell SHALL distinguish delivered account/intake capabilities from unfinished business functionality. Business placeholders SHALL NOT invent metrics, outcomes, identity, or successful business actions, nor imply uploads, approvals, or reconciliation work. Overview MAY provide a labeled Development connectivity panel; only a validated response for the current submission SHALL support a diagnostic success indication, never business completion or general service readiness.

#### Scenario: Inspect placeholder pages
- **WHEN** a user visits any destination before business features are implemented
- **THEN** the page describes its planned purpose and unavailable functionality without fabricated results; real account context is separately session-validated, and Overview's diagnostic panel claims only the outcome of its current verified round trip

#### Scenario: Diagnostic does not complete the product
- **WHEN** the Development connectivity panel on authenticated Overview displays a successful result
- **THEN** the business placeholder and unfinished-scaffold indication remain visible and no reconciliation or dependency-readiness claim is made, and diagnostic success alone never establishes authentication

#### Scenario: Finalized intake is not reconciliation
- **WHEN** a batch finalization receipt is displayed
- **THEN** ready identifies intake completion only, with no invented cases, analysis, clearance or payment authority

### Requirement: Mock-aligned shell and honest content states
The shell SHALL follow the mock's navy navigation, warm neutral surfaces, terracotta emphasis, organization header and account footer, using real context. Loading/error/no-access views SHALL be accessible and responsive. Unimplemented business destinations SHALL explain their pending functionality without sample metrics/actions. Prototype reset/expiry controls SHALL NOT appear in runtime product navigation.

#### Scenario: Desktop and narrow-screen review
- **WHEN** the shell is inspected at desktop and 390-pixel widths with keyboard navigation
- **THEN** it matches the scoped mock structure/theme, supports visible focus, heading focus, menu dismissal and readable wrapping without page overflow

#### Scenario: Account versus business delivery
- **WHEN** authenticated navigation works before the business-page stories
- **THEN** current account context is real while business content remains explicitly unavailable, with no copied Acme/Jamie identity or synthetic reconciliation results
#### Scenario: Mock adaptation for delivered intake
- **WHEN** the user creates or inspects intake
- **THEN** the mock-aligned layout uses real upload and validation feedback, View files and Inspect evidence actions, and explicit Finalize intake instead of sample processing or case outcomes

