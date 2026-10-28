# workspace-navigation Specification

## Purpose

Give teammates a locally runnable xSyncrAI workspace shell with consistent navigation and clearly unfinished page destinations, ready for later business-page implementation.

## Requirements

### Requirement: Workspace destinations
The shell SHALL identify the product as xSyncrAI and provide Overview (`/overview`), Review queue (`/review`), Batches (`/batches`), Client requests (`/clients`), Evidence library (`/evidence`), and Evaluation (`/evaluation`). Each destination SHALL have a distinct heading and an indication that its functionality is not implemented.

#### Scenario: Open the application root
- **WHEN** a user opens `/`
- **THEN** the application navigates to `/overview` and displays its placeholder inside the workspace shell

#### Scenario: Select a destination
- **WHEN** a user activates any workspace navigation link
- **THEN** the URL and page heading identify that destination and the current link is distinguishable visually and programmatically

### Requirement: Predictable URL navigation
Supported URLs SHALL work when opened directly or refreshed on the documented local development and preview servers. Browser back and forward SHALL restore the corresponding destination. Unknown paths SHALL show an understandable not-found view with a link back to Overview.

#### Scenario: Direct link and refresh
- **WHEN** a user opens or refreshes `/clients` on a documented local server
- **THEN** Client requests is displayed inside the shell without a server error

#### Scenario: Browser history
- **WHEN** a user visits Overview, then Batches, then uses back and forward
- **THEN** the displayed destination and current navigation indication follow the URL

#### Scenario: Unknown destination
- **WHEN** a user opens an unsupported path
- **THEN** a not-found view offers navigation to Overview without claiming the requested feature exists

### Requirement: Responsive accessible navigation
All workspace destinations SHALL remain reachable on desktop and narrow screens. Navigation links and the narrow-screen menu SHALL be keyboard-operable with accessible names, visible focus, and a current-page indication. Narrow layouts SHALL avoid page-level horizontal overflow.

#### Scenario: Desktop navigation
- **WHEN** the workspace is viewed at a desktop width
- **THEN** persistent navigation and the current page content are visible

#### Scenario: Narrow-screen navigation
- **WHEN** the user opens the menu at a 390-pixel viewport width and selects a destination
- **THEN** navigation is usable, the selected page is displayed, and the temporary menu closes

#### Scenario: Keyboard operation
- **WHEN** a user navigates with the keyboard
- **THEN** they can open and dismiss the temporary menu, select destinations, and identify focus without a pointer

### Requirement: Honest scaffold presentation
The shell SHALL identify itself as unfinished. Business placeholders SHALL NOT invent metrics, outcomes, identity, or successful business actions, nor imply uploads, approvals, or reconciliation work. Overview MAY provide a labeled Development connectivity panel; only a validated response for the current submission SHALL support a diagnostic success indication, never business completion or general service readiness.

#### Scenario: Inspect placeholder pages
- **WHEN** a user visits any destination before business features are implemented
- **THEN** the page describes its planned purpose and unavailable functionality without fabricated results; Overview's diagnostic panel claims only the outcome of its current verified round trip

#### Scenario: Diagnostic does not complete the product
- **WHEN** the Development connectivity panel displays a successful result
- **THEN** the business placeholder and unfinished-scaffold indication remain visible and no reconciliation, authenticated workspace, or dependency-readiness claim is made

### Requirement: Independent reproducible frontend
The frontend SHALL run without the application API or workflow services. It SHALL provide documented install, development, check, build, and local preview commands, a package lockfile, and a supported runtime declaration.

#### Scenario: Fresh setup
- **WHEN** a teammate uses the documented supported runtime and installs from the lockfile
- **THEN** the documented checks and build succeed and the shell runs locally without backend configuration

#### Scenario: Preview the build
- **WHEN** a teammate builds and starts the documented local preview
- **THEN** supported routes and placeholder navigation remain usable
