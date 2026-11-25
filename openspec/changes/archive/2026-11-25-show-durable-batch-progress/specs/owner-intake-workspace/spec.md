# Spec Delta

## ADDED Requirements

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
