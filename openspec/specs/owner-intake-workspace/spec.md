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

### Requirement: Server-driven five-stage carousel
The processing dialog SHALL show five distinct icons/colors for validation/readiness, extraction, matching, reconciliation and outcome preparation, following the mock. It SHALL center and enlarge the earliest unfinished batch stage, including queued peers, subdue neighbors, and explain concurrent activity using reported counts. Missing activity SHALL show pending or unavailable detail without simulated advancement.

#### Scenario: Multiple stages active
- **WHEN** extraction and matching are both active
- **THEN** extraction is centered and the explanation reports concurrent matching without claiming all files share one stage

#### Scenario: Fast stages or late opening
- **WHEN** several stages finish between observations or before the dialog opens
- **THEN** the carousel shows the latest reported snapshot after the displayed observed stage has remained visible for at least one second, visiting every stage card in order with its recorded state without delaying actual processing

#### Scenario: No active stage
- **WHEN** work is queued, stalled, unavailable or terminal
- **THEN** the dialog names that state, retains last-known context where available, and does not animate fabricated processing

### Requirement: Reopenable workspace processing
Starting an accepted analysis SHALL open a dismissible progress dialog. Closing it or browsing SHALL NOT stop processing. An organization-scoped workspace banner SHALL reopen progress using durable batch/submission identity, including after reload. Multiple submissions SHALL remain separately discoverable through bounded navigation rather than silently replacing one another.

#### Scenario: Continue browsing
- **WHEN** a user closes the dialog and navigates from Batches to Review or Overview
- **THEN** the job continues and View progress reopens the same submission without starting another analysis

#### Scenario: Reload away from batch details
- **WHEN** a reader reloads another workspace route while processing continues
- **THEN** authorized server discovery restores the active submission banner without depending on browser-local operation history

#### Scenario: Change organization or session
- **WHEN** the current organization or identity changes or the session ends
- **THEN** old dialogs, private progress, discovery results and timers clear and late responses cannot populate the new scope

### Requirement: Honest processing status presentation
The dialog and banner SHALL distinguish processing totals, accepted outcomes and review completion, show last actual progress and observation freshness, and label file/request cohorts. Queued, running, completed, partial-failure, failed, stalled and unavailable states SHALL have readable text. Unknown totals SHALL remain explicit. Production SHALL omit mock autoplay, manual stage controls, percentages and ETAs.

#### Scenario: Mixed terminal results
- **WHEN** execution finishes with accepted, failed, invalid, superseded or historical requests
- **THEN** final totals retain those distinctions and neither the dialog nor banner claims that every file passed or every case was cleared

#### Scenario: Failed refresh
- **WHEN** a progress request times out
- **THEN** the last observed state is retained with unavailable feedback and no invented completion; successful reconnection clears the outage using current server data

### Requirement: Accessible bounded stage motion
Stage transitions SHALL slide, scale and fade over approximately 1.4 seconds with floating tinted cards and concise centered explanations, without a duplicate checklist. Reduced-motion SHALL disable sliding, floating and scaling animation. Keyboard focus, dialog dismissal, screen-reader stage/state announcements, contrast and desktop/390-pixel layouts SHALL remain usable without repeated announcements on unchanged polls.

#### Scenario: Reduced-motion preference
- **WHEN** reduced motion is enabled
- **THEN** stage changes render without animation, retaining readable recap pauses and the same information

#### Scenario: Background polling with keyboard use
- **WHEN** an unchanged poll returns while a user browses with a keyboard
- **THEN** focus does not move and no repeated stage announcement interrupts the user

#### Scenario: Dismiss and reopen on a narrow viewport
- **WHEN** a keyboard user closes or reopens progress at 390 pixels
- **THEN** focus returns to an appropriate available control and the explanation, actions and stage carousel remain usable without page overflow

### Requirement: Responsive observation and readable stage dwell
The visible workspace SHALL poll every 2.5 seconds without overlapping requests. The dialog SHALL retain each stage for its minimum dwell, independently of execution. Closing or scope changes SHALL cancel presentation waits. Unavailable observation SHALL freeze the displayed cursor. Intermediate stage cards SHALL remain in order with their reported state.

#### Scenario: Several updates arrive during a stage dwell
- **WHEN** newer stages arrive before the displayed stage has been visible for one second
- **THEN** the latest snapshot refreshes the values while each intermediate stage card is still visited in order, without claiming completed work is running

### Requirement: Concise processing dialog with optional telemetry
The default processing dialog SHALL show the carousel, concise stage or completion explanation and navigation actions. Detailed counts, timestamps and the clearance/payment clarification SHALL be available under a collapsed Processing details disclosure. Failure, stalled and unavailable feedback SHALL remain visible without expanding details.

#### Scenario: Inspect optional processing details
- **WHEN** a user opens progress and then expands Processing details
- **THEN** the main view initially omits the detailed telemetry paragraphs and the disclosure reveals their real recorded values

#### Scenario: One request runs ahead of queued peers
- **WHEN** one request reaches outcomes while another remains queued for extraction
- **THEN** the batch stays focused on extraction until the earlier cohort finishes, rather than jumping forward and backward as each request starts

### Requirement: Ordered completion recap
The carousel SHALL visit every stage card in order starting at readiness, allowing a 1.4-second transition followed by at least one settled second. Results SHALL remain available throughout. Completed stages SHALL use completed labels. Missing telemetry SHALL retain its reported state and explicitly label absent detail without inventing completion.

#### Scenario: Processing finishes before the next poll
- **WHEN** a snapshot confirms all five stages completed while the dialog still displays extraction
- **THEN** matching, reconciliation and outcomes are each displayed in order with completed labels and the minimum presentation duration

#### Scenario: Open a completed batch
- **WHEN** progress is first opened for a batch with all five confirmed completed stages
- **THEN** the carousel starts at completed readiness and visits all five stages while clearly stating that processing has already finished

#### Scenario: Missing intermediate telemetry in a fast run
- **WHEN** extraction is displayed and a later snapshot targets outcomes without matching or reconciliation observations
- **THEN** both intermediate cards are visited for the minimum dwell with missing detail explicit, without claiming they completed

### Requirement: Analysis retry survives a same-tab reload

The workspace SHALL keep an uncertain Start analysis or Rerun checks command through a same-tab
reload when session storage is available. It SHALL restore a retry only for the verified
owner, active organization and matching target. The workspace opens in the first active
organization by ID after reload.

#### Scenario: Retry after a reload
- **WHEN** an owner's analysis response was lost and the same tab reloads into that organization's matching target
- **THEN** after session verification the workspace offers an explicit retry, or displays the original receipt if readiness has confirmed it
- **AND** an explicit retry sends the identical body and idempotency key with a fresh CSRF proof
- **AND** reload never submits a command automatically

#### Scenario: Reload opens a different organization
- **WHEN** a multi-organization owner's saved command belongs to a different organization from the one selected after reload
- **THEN** the workspace does not offer that retry in the selected organization
- **AND** an explicit switch to the command's organization clears the saved retry

#### Scenario: Another scope after a reload
- **WHEN** the reloaded session belongs to another account, or the user is no longer an owner of that organization
- **THEN** the saved command is removed and no retry is offered

#### Scenario: Authority ends
- **WHEN** the owner signs out, the session is rejected or expires, the account is replaced, or the owner changes organization
- **THEN** every saved analysis command is removed
