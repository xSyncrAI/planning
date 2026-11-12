# owner-intake-workspace Specification

## Purpose

Provide an authenticated, persistent browser workspace for collecting, finalizing and safely inspecting organization-owned evidence without implying business reconciliation.

## Requirements

### Requirement: Persistent batch and evidence browsing
The workspace SHALL show persisted organization-scoped batches at /batches and admitted documents at /evidence, with bounded pagination, batch filtering for evidence and refreshable loading, empty and error states. Batch details SHALL be directly addressable and show admitted files, transfer failures and finalization receipts after reload.

#### Scenario: Reload existing intake
- **WHEN** an authorized user reloads /batches or opens an existing batch detail URL
- **THEN** the current organization's persisted records appear without requiring browser-local upload history

#### Scenario: Library filtering and pagination
- **WHEN** a user filters evidence by batch or requests the next page
- **THEN** only matching scoped records appear and an empty result is distinguished from a request failure

### Requirement: Bounded upload and honest progress
Authorized writers SHALL create named batches and upload PDF, CSV, TXT and EML files using the current admission limits: 10 files, 10,000,000 bytes per file and 50,000,000 bytes per request. The UI SHALL distinguish transfer activity from admitted file identities and security validation; client checks SHALL NOT assert safety or partial admission.

#### Scenario: Supported selection
- **WHEN** a writer chooses or drops a supported file list within limits
- **THEN** filenames and limits are shown and explicit submission starts a real whole-request transfer

#### Scenario: Oversized selection or failed transfer
- **WHEN** selection exceeds a bound or a transfer fails
- **THEN** actionable feedback appears without inventing a successful subset; persisted attempt inspection remains available

#### Scenario: Transfer completion
- **WHEN** all bytes have been sent but admission or security validation is unfinished
- **THEN** the UI does not label the files safe or intake ready

### Requirement: Recoverable operation identity
Upload retries after an uncertain response SHALL retain the same key and exact ordered payload. A terminal failed admission SHALL require an explicit new attempt with a new key. Finalization retries SHALL retain their key and included/excluded sets. The UI SHALL NOT automatically replay mutations after session or CSRF recovery, and SHALL prevent duplicate submission while an operation is pending.

#### Scenario: Lost upload response
- **WHEN** an upload response is lost while the page retains its files
- **THEN** explicit retry uses the same key, file order and bytes and recovers the original admission if committed

#### Scenario: Reload without file bytes
- **WHEN** the page reloads after uncertain upload completion
- **THEN** the UI inspects persisted state before offering a new upload and never silently resubmits reselected files as an old operation

### Requirement: Distinct validation and interpretation status
Batch details and library rows SHALL display safe security-validation status and reasons separately from normalization status. Pending/running/retry states SHALL refresh with bounded polling while visible. Scanner outages, deferred PDF extraction and unsupported normalization SHALL remain distinguishable from security failure and business outcomes.

#### Scenario: Deferred extraction with safe original
- **WHEN** a security-validated PDF has deferred normalization
- **THEN** the UI shows both states and permits authorized original access without claiming extracted fields or completed reconciliation

#### Scenario: Scanner unavailable
- **WHEN** inspection reports pending validation with a scanner-unavailable reason
- **THEN** the UI explains the dependency delay and does not offer finalization for that pending file

### Requirement: Explicit finalization and retained exclusions
The UI SHALL offer finalization only with a nonempty included set of security-validated files and explicit exclusion of every terminal security-failed file. Pending files and active initial transfers SHALL block submission. Confirmation SHALL disclose that finalization closes admission and preserves excluded history; the server SHALL remain authoritative on races and readiness.

#### Scenario: Mixed safe and failed files
- **WHEN** a writer explicitly confirms exclusion of failed files and includes every validated file
- **THEN** finalization submits a complete disposition and displays the committed receipt and frozen membership

#### Scenario: Readiness changes before commit
- **WHEN** a concurrent transfer or stale validation causes a finalization conflict
- **THEN** the UI refreshes inspection, explains the conflict and does not claim readiness

### Requirement: Safe original evidence actions
Evidence actions SHALL use the authorized content endpoint and preserve its profile-specific handling: inline PDF, inert plain text TXT/EML, and CSV attachment. Unsafe or unfinished files SHALL have no enabled open action. Denials and unavailable content SHALL show safe feedback without rendering error bodies as evidence or exposing private storage identifiers.

#### Scenario: Email includes markup
- **WHEN** a user opens a validated plain-text EML containing HTML-looking text
- **THEN** headers and body remain inert text and no markup executes

#### Scenario: Permission or integrity changes
- **WHEN** content access returns 401, 403, 404, 409 or 503
- **THEN** no evidence bytes are displayed and appropriate session, permission, unavailable or retry feedback appears

### Requirement: Organization and session lifecycle isolation
The intake workspace SHALL clear files, operation identities, private results, previews and timers when organization or identity changes or the session ends. Late responses SHALL NOT repopulate prior context. Viewers SHALL have read actions only; owners/reviewers SHALL use existing write authority and session CSRF for mutations.

#### Scenario: Switch during upload or preview
- **WHEN** a user switches organization while an earlier request is in flight
- **THEN** the old page state and preview are cleared and its late response cannot populate the new organization

#### Scenario: Viewer visits intake
- **WHEN** a current viewer opens Batches or Evidence library
- **THEN** scoped browsing remains available and create/upload/finalize controls are unavailable

### Requirement: Accessible mock-aligned intake experience
The pages SHALL follow the mock's Batches, New batch/progress and Evidence library layout and theme with keyboard-operable file selection, visible focus, announced errors/status and usable desktop/390-pixel layouts. Intake actions SHALL say View files, Inspect evidence and Finalize intake; ready SHALL mean intake finalized without cases, analysis, clearance or payment claims.

#### Scenario: Narrow-screen keyboard intake
- **WHEN** a user operates upload and finalization at a 390-pixel viewport with a keyboard
- **THEN** controls and feedback remain usable without page overflow and finalization clearly describes intake readiness
