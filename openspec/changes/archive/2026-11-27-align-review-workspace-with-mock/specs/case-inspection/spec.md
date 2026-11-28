# Spec Delta

## ADDED Requirements

### Requirement: Bounded queue reconciliation result projection
Case collection rows SHALL expose a bounded authoritative reconciliation-result summary with availability, accepted-result identity and freshness. Labels SHALL derive from persisted deterministic findings and proven applicable resolutions, not status, selected filters or model prose. Multiple issues and unknown coverage SHALL remain explicit. Existing collection consumers SHALL remain compatible.

#### Scenario: Mixed or stale results
- **WHEN** a row has multiple findings, human-resolved checks or stale accepted findings
- **THEN** its summary identifies the actual issue categories and current/historical basis without claiming deterministic passes from human resolution or current clearance from stale results

#### Scenario: Unknown result
- **WHEN** no accepted result or safe complete projection is available
- **THEN** availability explains the absence and the row does not infer results from status or replace unavailable values with a successful check

#### Scenario: Bounded collection
- **WHEN** a reader searches or pages through a large queue
- **THEN** result summaries accompany the bounded authorized page under the same observation as rows/counts, without client detail fan-out or collection traversal, and existing cursor/filter semantics remain valid

### Requirement: Authorized bounded review context
A queue-context read SHALL apply organization and effective queue filters and return at most one suggested actionable case, bounded evidence links and explicit context availability. Selection SHALL use the existing deterministic server order, skipping nonactionable cases. Empty success SHALL be established by the server, distinct from dependency failure and bounded-search limits. Reads SHALL create no business writes or provider calls.

#### Scenario: Filtered suggestion
- **WHEN** a reader requests context for a searched batch/cohort
- **THEN** the selected awaiting-review case matches those predicates, uses server order independently of the table cursor, and includes its version, accepted-result binding and selection basis

#### Scenario: Unavailable or revoked context
- **WHEN** dependency failure, version change or loss of membership prevents context inspection
- **THEN** the response reports safe unavailability/conflict/denial, exposes no foreign metadata or private paths and cannot be interpreted as queue completion

#### Scenario: Safe evidence and processing metadata
- **WHEN** context provides links or pack/batch information
- **THEN** each has a scoped authorized identity and explicit availability, policy labels appear only when proven, originals independently reauthorize security/content access and processing completion remains separate from review completion

### Requirement: Published additive review projection contracts
The new projections SHALL publish versioned schemas, limits, availability states, filter rules and executable examples. Existing collection/detail/check/history consumers SHALL remain supported. Result fields and context SHALL preserve exact decimal strings, nulls and current authority, excluding raw private envelopes, credentials and evaluation labels.

#### Scenario: Older consumer and partial deployment
- **WHEN** an older client reads the updated API or a newer client reaches an API lacking the projection
- **THEN** existing reads retain their meaning; newer presentation shows explicit missing capability without fabricated results, while deployment acceptance remains incomplete until the required API is present
