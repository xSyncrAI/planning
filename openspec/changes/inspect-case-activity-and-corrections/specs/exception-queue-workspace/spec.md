## ADDED Requirements

### Requirement: Persisted read-only case activity
The case page SHALL offer explicit bounded inspection of persisted activity and
correction commands through existing authorized reads. It SHALL preserve API order,
recorded timestamps and actor uncertainty without fabricating names or complete totals.
This read-only slice SHALL NOT expose correction, decision, rerun or payment actions.

#### Scenario: Inspect activity
- **WHEN** an authorized reader selects Activity
- **THEN** only persisted events are shown in server order with recorded time and actor, and an empty success remains distinct from failure

#### Scenario: No-op correction
- **WHEN** the recorded correction receipt says no input changed
- **THEN** the entry identifies no input change rather than claiming a new revision or analysis

### Requirement: Exact historical correction inspection
Readers SHALL explicitly open a correction's supplied rationale and bounded operations.
Historical values SHALL preserve precision and missingness without inheriting current
currency, source membership, business outcome or relationship authority.

#### Scenario: Exact before and after
- **WHEN** a recorded decimal is longer than JavaScript safe numeric precision
- **THEN** before/after strings remain exact, null and empty values remain distinct, and no browser calculation or rounding occurs

#### Scenario: Historical evidence lineage
- **WHEN** a correction records citation and provenance identities
- **THEN** the original identities remain inspectable without being relabeled as current quotes or per-check source relationships

### Requirement: Scope-consistent history reads
Loaded history SHALL match the parent case context. Context-free correction resources
SHALL be bracketed by revision/result/version checks, and continuation URLs SHALL stay
within the selected case and command. Denial, drift or expiry SHALL clear loaded history.

#### Scenario: Case changes during a correction read
- **WHEN** the post-read context differs from the parent case detail
- **THEN** the correction is not displayed and the reader receives an explicit refresh path

#### Scenario: Late response after navigation
- **WHEN** an old case or organization request completes after its scope ends
- **THEN** it cannot restore old history, rationale or error state, nor end a replacement session

### Requirement: Accessible bounded historical navigation
History views and operation pages SHALL support keyboard navigation, honest page scope,
contained narrow-screen layouts, visible heading focus and explicit safe error recovery.
Completion SHALL preserve deliberate focus movement made while a request is pending.

#### Scenario: Navigate correction operations
- **WHEN** another operation page is available and the reader moves forward then backward
- **THEN** the recorded rationale remains associated with that command and the correct bounded operation pages return

#### Scenario: Error during inspection
- **WHEN** a historical read is denied or becomes inconsistent
- **THEN** loaded private history is cleared and a safe error heading and Refresh case control are available without replaying any mutation
