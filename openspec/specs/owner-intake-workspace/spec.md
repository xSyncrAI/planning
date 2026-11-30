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
The default processing dialog SHALL show the five-stage carousel and illustration, live batch status, visual queued/running/completed/failed request counts, accepted and awaiting-outcome totals, stage activity badges, concise batch activity and navigation. Detailed cohort accounting, timestamps, safe reasons and the clearance/payment clarification SHALL remain under a collapsed Processing details disclosure. Failure, stalled and unavailable feedback SHALL remain visible without expanding details.

#### Scenario: Inspect optional processing details
- **WHEN** a user opens progress and then expands Processing details
- **THEN** the main view shows the visual workload and outcome summary, while the disclosure reveals the detailed telemetry paragraphs and their real recorded values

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

### Requirement: Stage-specific processing illustrations
Each stage SHALL have a distinct illustration matching the approved mock: document/shield, document/field extraction, linked supporting records, comparison checks and report tray. Illustrations SHALL explain the operation without asserting unreported fields, matches, check passes or business outcomes. Activity motion SHALL require the displayed stage to be observed running and SHALL stop for queued, completed, failed, blocked, stalled or unavailable states.

#### Scenario: Validation already finished before analysis
- **WHEN** the readiness stage is presented after intake validation completed
- **THEN** the illustration is static and explains that source-file checks finished before analysis

#### Scenario: Active extraction loses observation
- **WHEN** the displayed extraction stage loses current stage observation while execution totals remain readable
- **THEN** the scan illustration stops and no decorative field is presented as an actual extracted value

### Requirement: Visual request distribution and concurrent activity
The workspace SHALL show labeled queued, running, completed and failed request counts with a distribution strip. Up to 30 requests SHALL use bounded count tiles; larger cohorts SHALL use aggregate segments. Stage badges SHALL expose observed concurrent activity without adding overlapping stage counts together. Unknown totals SHALL remain unknown, and files and member work SHALL remain separate from request counts. No percentage or ETA SHALL be shown.

#### Scenario: Fifteen requests from four source files
- **WHEN** four included files feed fifteen requests with seven completed and eight running
- **THEN** fifteen count tiles and the corresponding strip show that request distribution, while file readiness separately reports four files

#### Scenario: Large cohort
- **WHEN** the selected submission contains one thousand requests
- **THEN** aggregate segments and labeled counts appear without creating one thousand animated elements or fetching all request pages

#### Scenario: Unknown denominator or no requests
- **WHEN** a cohort total is unavailable or zero
- **THEN** the UI shows an explicit unknown or empty state without dividing by zero or filling the strip as complete

#### Scenario: Extraction and matching overlap
- **WHEN** requests participate in both stages and another request has failed
- **THEN** badges retain both reported active counts and the failure without implying independent unique cohorts

### Requirement: Independent live status and stage recap
The live header, workload counters, outcome totals and banner SHALL follow the latest authorized observation independently of the presented carousel stage. The existing ordered recap and dwell SHALL remain, with completed-stage labels and an explicit recap explanation. Accepted results SHALL remain accessible during processing and recap. Closing the dialog SHALL leave processing running and permit reopening or reload recovery for the same submission.

#### Scenario: Terminal observation arrives during extraction presentation
- **WHEN** processing finishes while the carousel is presenting extraction
- **THEN** the live header immediately reports the terminal state, the ordered completed-stage recap continues without activity motion, and View cases is available

#### Scenario: Early accepted results
- **WHEN** some outcomes are accepted while peers are still processing
- **THEN** the accepted total and View cases navigation expose available results without asserting that the whole batch or human review is complete

### Requirement: Independently readable freshness and failure states
The workspace SHALL distinguish unavailable stage detail with readable recorded execution totals from full refresh failure, stalled advancement and processing failure. Retained counts SHALL be labeled last observed when their read fails. Current read success SHALL NOT imply recent worker advancement. Stage illustrations SHALL not imply new activity while stage observation is unavailable or stalled.

#### Scenario: Stage detail missing while execution read succeeds
- **WHEN** execution totals are returned successfully but stage detail is unavailable
- **THEN** the workload remains readable, stage detail is labeled unavailable and the last observed stage is retained without active illustration motion

#### Scenario: Entire progress refresh fails
- **WHEN** no fresh authorized progress or execution read succeeds
- **THEN** the UI retains last-known totals with an unavailable label and does not announce completion or restart the run

#### Scenario: Partial or total failure
- **WHEN** some or all requests fail
- **THEN** failures are visible without opening details, failed requests do not appear as successful outcomes, and retained evidence and existing result navigation remain available

### Requirement: Grounded activity and completion summary
Batch activity and expandable request activity SHALL use authorized selected-submission observations and bounded pagination. Completion SHALL show actual accepted-run auto-clear/review-required/human-resolved categories with coverage and freshness; unavailable categories SHALL not become zero or fixed mock values. Historical, superseded and invalid results SHALL remain distinguishable. Business review and current case navigation SHALL remain separate from the recorded run summary.

#### Scenario: Completion with mixed accepted outcomes
- **WHEN** the submission's authoritative accepted-run summary contains six auto-cleared and nine review-required outcomes
- **THEN** the completion report displays those categories and states that review is separate, without inferring clearance from execution success

#### Scenario: Outcome summary fails or case is later reviewed
- **WHEN** the outcome-summary read is unavailable or a later human decision changes current case state
- **THEN** the UI labels unavailable coverage or identifies the summary as accepted run outcomes rather than substituting current batch counts

#### Scenario: Human-resolved or superseded accepted run
- **WHEN** a run contains a recorded human-resolved outcome or its accepted request is later superseded
- **THEN** Human-resolved has its own category and the original accepted-run categories remain stable, while current case state is identified separately

#### Scenario: Inspect activity
- **WHEN** an authorized reader expands request activity or requests another page
- **THEN** only bounded selected-submission observations appear with safe reasons and no fabricated chronological events, evidence content or mock request identities

### Requirement: Independent read recovery after processing completion
Execution totals, stage observations, accepted-run summaries and expanded request activity SHALL retain independent availability and last-success information. A failed optional read SHALL not invalidate other successful reads. Transient outcome-summary failures SHALL receive bounded visible-page retries after execution becomes terminal, without reopening the dialog or restarting work. Scope changes and authorization loss SHALL cancel reads and reject late responses.

#### Scenario: Execution finishes while summary is unavailable
- **WHEN** execution becomes terminal and the outcome-summary read has failed transiently
- **THEN** terminal execution remains visible, summary coverage is explicitly unavailable, and bounded retries recover it in place without closing and reopening

#### Scenario: Activity failure with valid outcomes
- **WHEN** an expanded request-activity read fails while execution and outcome reads succeed
- **THEN** only request activity shows unavailable/last-observed feedback and valid workload/outcome information remains visible

#### Scenario: Successful summary or unsupported coverage
- **WHEN** a terminal summary has been read successfully with matching coverage, or the deployment explicitly reports unsupported coverage
- **THEN** automatic summary retries stop until an explicit refresh or reopen, without inventing unavailable category values

### Requirement: Blocked stage badge semantics
Stage badges and details SHALL distinguish blocked participants from legitimate queued work. A stage containing only blocked participants SHALL say Blocked, while mixed stages SHALL retain active, queued and blocked information. Activity illustrations SHALL remain static for blocked work. Legacy reads without blocked detail SHALL explicitly identify that limit instead of inventing blocked counts.

#### Scenario: Failed extraction with blocked matching
- **WHEN** extraction fails and matching cannot start for that participant
- **THEN** matching is labeled blocked by the earlier failure rather than waiting to start

#### Scenario: Blocked and active peers
- **WHEN** a stage contains both running and blocked participants
- **THEN** its badge or supporting detail exposes both cohorts and does not mark all requests blocked

### Requirement: Accessible expanded processing composition
The expanded dialog SHALL provide the mock's desktop composition and a usable stacked 390-pixel layout. Keyboard controls, focus restoration, status text and contrast SHALL remain usable. Reduced motion and a pause-motion preference SHALL disable nonessential animation without pausing jobs or status refresh. Polls with unchanged meaningful state SHALL not repeat announcements or move focus. Scenario, autoplay, replay and feature-comparison controls SHALL remain mock-only.

#### Scenario: Keyboard browsing and unchanged polling
- **WHEN** a keyboard user inspects details while identical observations arrive
- **THEN** focus and disclosure state are retained and no repeated live-region announcement occurs

#### Scenario: Reduced motion or pause motion
- **WHEN** the system requests reduced motion or the user pauses motion
- **THEN** carousel transitions and stage illustration motion are disabled while labels, counters, polling and result navigation continue

#### Scenario: Narrow layout and production controls
- **WHEN** the real processing dialog is opened at 390 pixels
- **THEN** scene, counters, details and actions remain operable without horizontal overflow and mock scenario/replay/feature controls are absent
