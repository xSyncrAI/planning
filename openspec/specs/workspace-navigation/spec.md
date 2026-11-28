# workspace-navigation Specification

## Purpose

Give teammates a locally runnable xSyncrAI workspace shell with consistent navigation and clearly unfinished page destinations, ready for later business-page implementation.

## Requirements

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

### Requirement: Predictable URL navigation
Supported URLs SHALL work when opened directly or refreshed on the documented local development and preview servers. Browser back and forward SHALL restore the corresponding destination. Session checks SHALL gate private navigation. Unknown paths SHALL show an understandable not-found view with a guarded link back to Overview.

#### Scenario: Direct link and refresh
- **WHEN** a user opens or refreshes `/clients` on a documented local server
- **THEN** the URL resolves without a server error, and Client requests appears only after valid session/membership checks; signed-out visitors receive the account handoff

#### Scenario: Browser history
- **WHEN** a user visits Overview, then Batches, then uses back and forward
- **THEN** the displayed destination and current navigation indication follow the URL while session guards continue to apply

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

### Requirement: Independent reproducible frontend
The frontend SHALL start without the application API or workflow services; public diagnostics and safe session-error views SHALL remain available, but private workspace content SHALL require verified session context. It SHALL provide documented install, development, check, build, and local preview commands, a package lockfile, and a supported runtime declaration.

#### Scenario: Fresh setup
- **WHEN** a teammate uses the documented supported runtime and installs from the lockfile
- **THEN** the documented checks/build succeed, and the frontend runs with public diagnostics and a retryable session-service error without inventing an authenticated workspace

#### Scenario: Preview the build
- **WHEN** a teammate builds and starts the documented local preview
- **THEN** public routes resolve, and private placeholder navigation works after valid session/membership checks

### Requirement: Current owner and organization context
The workspace SHALL display identity and organization/role only from a validated current-account response. Selection SHALL be limited to active memberships, kept in memory and revalidated on session changes. Empty memberships SHALL show a no-access state outside owner navigation. Client selection SHALL NOT grant server authority or imply unimplemented business permissions.

#### Scenario: Initial membership and switching
- **WHEN** a valid owner has one or multiple active memberships
- **THEN** the initial organization is chosen deterministically from returned memberships, additional memberships can be selected explicitly, and prior organization content/state is cleared on a switch

#### Scenario: Membership disappears
- **WHEN** revalidation removes the selected membership
- **THEN** its content/state is cleared and the user must choose a remaining membership or receives the empty-access state, without silently displaying a different organization's records

#### Scenario: No membership or malformed response
- **WHEN** the API returns no memberships or an invalid account-context structure
- **THEN** no workspace data/navigation is shown; the former offers account sign-out and the latter shows a safe retryable service error

### Requirement: Safe session checking and account handoff
Private routes SHALL validate the cookie-backed current account before rendering. Initial 401 SHALL lead to `/login`; a later 401 SHALL clear private state with session-ended feedback. Network, timeout, malformed-response and 5xx failures SHALL remain retryable service errors rather than successful authentication or sign-out. Only allowlisted internal destinations SHALL survive an account handoff.

#### Scenario: Slow startup and retry
- **WHEN** current-account validation is pending or fails with an unavailable dependency
- **THEN** an accessible loading or retry state appears without cached identity, owner navigation or a fabricated successful session

#### Scenario: Account pages not delivered yet
- **WHEN** a signed-out user reaches `/login` before 052
- **THEN** the page honestly identifies the pending sign-in UI and links to public diagnostics, without a sample-login bypass or credential form

#### Scenario: Return target cannot escape the application
- **WHEN** a handoff is given an external, unknown or token-bearing return target
- **THEN** it falls back to Overview and never redirects to that target or persists secrets

#### Scenario: Account pages available
- **WHEN** a signed-out user reaches `/login` after account-page delivery
- **THEN** a real sign-in form replaces the temporary handoff, and successful credential submission still requires current-account validation before safe internal navigation; existing no-access, organization-selection and expiry behavior remains authoritative

### Requirement: Expiry and stale-session safety
The UI SHALL honor fixed server expiry without renewal, revalidate on protected navigation and foreground resume, and clear private state when the session ends or identity changes. Late responses from an earlier session, organization or sign-out operation SHALL NOT restore stale context. Cross-tab notifications SHALL trigger invalidation/revalidation, never confer authority.

#### Scenario: Expired or revoked session
- **WHEN** expiry is reached or revalidation reports revocation, disablement, password-reset fencing or another session change
- **THEN** private content is removed, the correct account handoff/error state appears and no timer or browser history restores previous authority

#### Scenario: Late response after logout or switching
- **WHEN** an older request resolves after sign-out, identity change or organization selection
- **THEN** its result cannot repopulate cleared account or organization state

### Requirement: Shared shell sign-out and secret handling
Sign-out SHALL use the owner cookie, exact same-origin browser context and matching in-memory CSRF proof, prevent duplicate submission and clear private state on confirmed success or 401. A 403 SHALL offer proof recovery and explicit retry; dependency failure SHALL NOT claim successful revocation. Passwords, cookies and CSRF/token secrets SHALL NOT enter persisted state, URLs, logs or state-inspection history.

#### Scenario: Successful or already-ended session
- **WHEN** sign-out returns success or confirms the session is already invalid
- **THEN** the UI removes account/organization data and reaches the signed-out account destination without replaying protected work

#### Scenario: Failed revocation or rotated proof
- **WHEN** sign-out receives a dependency error or proof-related 403
- **THEN** it presents an actionable retry state, preserves no false success indication and never automatically replays an unsafe request

### Requirement: Mock-aligned shell and honest content states
The shell SHALL follow the mock's navy navigation, light blue-slate canvas, white content surfaces and indigo emphasis, organization header and account footer, using real context. Loading/error/no-access views SHALL be accessible and responsive. Unimplemented business destinations SHALL explain their pending functionality without sample metrics/actions. Prototype reset/expiry controls SHALL NOT appear in runtime product navigation.

#### Scenario: Desktop and narrow-screen review
- **WHEN** the shell is inspected at desktop and 390-pixel widths with keyboard navigation
- **THEN** it matches the scoped mock structure/theme, supports visible focus, heading focus, menu dismissal and readable wrapping without page overflow

#### Scenario: Account versus business delivery
- **WHEN** authenticated navigation works before the business-page stories
- **THEN** current account context is real while business content remains explicitly unavailable, with no copied Acme/Jamie identity or synthetic reconciliation results
#### Scenario: Mock adaptation for delivered intake
- **WHEN** the user creates or inspects intake
- **THEN** the mock-aligned layout uses real upload and validation feedback, View files and Inspect evidence actions, and explicit Finalize intake instead of sample processing or case outcomes

### Requirement: Consistent application surfaces
Delivered workspace pages and dialogs SHALL share the final mock palette: white content surfaces, cool headers, subtle shadows and dark readable text over a light blue-slate canvas. Explanation panels SHALL use pale blue surfaces with readable dark text. Source-document paper SHALL remain white. Pending destinations SHALL receive consistent styling without fabricated functionality.

#### Scenario: Inspect delivered destinations
- **WHEN** an owner visits Overview, Batches, batch detail, Evidence library, Review queue, case inspection or an unfinished destination
- **THEN** the final mock palette is consistent across content, tables, explanation sections, loading, empty and error states, with no superseded ivory, dark-slate content panels or terracotta emphasis

#### Scenario: Inspect evidence and dialogs
- **WHEN** the user opens an available evidence viewer or dialog
- **THEN** document paper stays white, text and tables remain readable, and dialog surfaces use cool headers and content colors consistent with their purpose

#### Scenario: Processing palette reuse
- **WHEN** a processing dialog is delivered by its owning story
- **THEN** it uses the shared cool dialog palette with blue informational and neutral guidance surfaces while retaining distinct stage icon colors

### Requirement: Accessible theme states
Primary actions, accent text and focus SHALL use the indigo palette with distinct hover, selected and disabled states. Warning, success, error and informational states SHALL retain distinct semantic colors and textual or icon cues. Enabled text SHALL meet 4.5:1 contrast, or 3:1 for large text; required control boundaries and focus indicators SHALL meet 3:1 against adjacent colors.

#### Scenario: Keyboard and control states
- **WHEN** users tab through links, buttons, fields, selects, tabs, accordions and dialog controls at desktop and 390px widths
- **THEN** focus is visible and unclipped, selected states remain identifiable, disabled controls remain distinguishable, and readable content does not create page-level horizontal overflow

#### Scenario: Semantic results and explanations
- **WHEN** warning, success, error and informational feedback or long explanations appear
- **THEN** their meaning remains distinguishable beyond color, text retains accessible contrast and wrapping, and indigo branding does not recolor every outcome as a primary action

### Requirement: Same-authority foreground review recovery
After successful foreground revalidation of the same session, user, organization and role, the review workspace SHALL recover in-memory reading intent, focus/scroll and supported version-bound drafts. Private content and interaction SHALL remain gated during validation. Restored intent SHALL trigger authorized fresh reads; it SHALL NOT restore eligibility, extend expiry or automatically submit any command.

#### Scenario: Return to an inspected historical run
- **WHEN** a reader returns from another app and foreground validation succeeds for unchanged authority
- **THEN** the selected case/run, reading position and supported disclosure state are recovered without replacing it with current accepted findings

#### Scenario: Return to an uncertain owner command
- **WHEN** a dispatched command may have committed before foreground revalidation
- **THEN** unchanged-authority recovery preserves its original body/key as uncertain for explicit retry or receipt inspection, never as a new automatically submitted action

### Requirement: Private recovery fencing and disposal
Recovery snapshots SHALL remain bounded in tab memory, excluded from persisted stores, URLs, logs and development state inspection. They SHALL be inaccessible to private routes until successful authority validation, expire no later than server session expiry and be cleared on logout, page teardown, identity/session replacement, selected-role or organization changes and access loss. Earlier responses SHALL NOT repopulate a cleared scope.

#### Scenario: Membership revoked while away
- **WHEN** foreground validation removes the active membership or changes its role
- **THEN** the old private draft/reading snapshot is discarded, normal access handling applies and no hidden command is replayed

#### Scenario: Dependency error during validation
- **WHEN** current-account validation fails because the service is unavailable
- **THEN** no cached private content or interaction appears; explicit validation retry is offered and any still-bounded snapshot grants no authority

#### Scenario: Context changed under a preserved draft
- **WHEN** authority is unchanged but fresh case or eligibility reads show a version/scope change
- **THEN** an unsubmitted draft requires refreshed inspection and renewed review; an uncertain dispatched command retains exact-retry semantics and cannot be silently rebased

### Requirement: Reference shell geometry and hierarchy
The authenticated shell SHALL match the pinned final mock's navigation/topbar dimensions, content width/padding, typography scale, icons, selected navigation, organization context and account/footer composition. It SHALL adapt long real identities and multiple memberships without inventing identity or hiding authorized navigation. Shared changes SHALL retain account, Overview and intake usability.

#### Scenario: Desktop reference comparison
- **WHEN** the app and pinned mock are compared at identical desktop viewport, zoom and fonts
- **THEN** shell proportions, content start, spacing and heading hierarchy agree with the reference, while identity and membership controls use actual validated context

#### Scenario: Narrow menu and shared destinations
- **WHEN** keyboard users open/dismiss the 390px menu and visit review, Overview, accounts or intake
- **THEN** navigation, visible focus, safe heading destinations and readable wrapping remain usable without page overflow or regression of real session/organization controls

#### Scenario: Production footer
- **WHEN** the shell footer is shown
- **THEN** it retains synthetic-evidence and no-payment-authority guidance without prototype reset controls, sample identity, UI-concept claims or unsupported provider claims
