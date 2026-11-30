# Spec Delta

## MODIFIED Requirements

### Requirement: Concise processing dialog with optional telemetry
The default processing dialog SHALL show the five-stage carousel and illustration, live batch status, visual queued/running/completed/failed request counts, accepted and awaiting-outcome totals, stage activity badges, concise batch activity and navigation. Detailed cohort accounting, timestamps, safe reasons and the clearance/payment clarification SHALL remain under a collapsed Processing details disclosure. Failure, stalled and unavailable feedback SHALL remain visible without expanding details.

#### Scenario: Inspect optional processing details
- **WHEN** a user opens progress and then expands Processing details
- **THEN** the main view shows the visual workload and outcome summary, while the disclosure reveals the detailed telemetry paragraphs and their real recorded values

#### Scenario: One request runs ahead of queued peers
- **WHEN** one request reaches outcomes while another remains queued for extraction
- **THEN** the batch stays focused on extraction until the earlier cohort finishes, rather than jumping forward and backward as each request starts

## ADDED Requirements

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
