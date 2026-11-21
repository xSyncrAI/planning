# Spec Delta

## MODIFIED Requirements

### Requirement: Provider attempt budgets
Legacy graph execution SHALL allow at most six provider attempts including retries, and 30 seconds per attempt. V3 matching SHALL enforce its frozen batch/execution ceiling, default six and maximum 24. Ordinary stage operations SHALL allow at most two attempts. Live matching SHALL instead allow up to eight requests per case investigation (default four), counting every turn and transient retry against the same frozen execution ceiling. Only transient connection, timeout, rate-limit and server failures SHALL receive one retry. Hidden SDK retries and model repair loops SHALL be disabled. Backoff SHALL start at one second with jitter and respect Retry-After only within remaining time.

#### Scenario: Invalid extraction schema
- **WHEN** a provider returns a malformed extraction response
- **THEN** validation rejects it without a repair call or transient retry and records the extraction failure

#### Scenario: Exhausted call budget
- **WHEN** the frozen provider attempt ceiling has been reached
- **THEN** no additional provider attempt starts in that execution

## ADDED Requirements

### Requirement: Explicit integrated live matching
Integrated owner CSV/EML analysis SHALL default to deterministic mode. Explicit server-selected live matching SHALL run only for unresolved relations after exact matching, using an allowlisted OpenAI model. Exact and reviewer-confirmed links, authoritative candidate sets, checks and clearance policy SHALL remain unchanged. Missing configuration SHALL be visible without claiming live success.

#### Scenario: Exact-match control
- **WHEN** every required relation is confirmed in live mode
- **THEN** no matching provider call occurs and participation is recorded as not needed

#### Scenario: Missing live configuration
- **WHEN** live matching is selected without valid credentials or model configuration
- **THEN** no call occurs and inspection reports unavailable configuration rather than successful live matching

### Requirement: Snapshot-only matching tools
Live matching SHALL offer candidate-list and candidate-evidence tools selected by the model over the immutable authorized case snapshot. Tool arguments, relation/source membership and candidate scope SHALL be validated before reads. Evidence SHALL be treated as untrusted data. Tools SHALL expose no arbitrary retrieval, organization selectors, evaluation labels or mutations.

#### Scenario: Agent chooses evidence
- **WHEN** an unresolved case has permitted candidates
- **THEN** the model can list candidates and choose evidence to inspect before recommending or abstaining

#### Scenario: Foreign or injected tool request
- **WHEN** a tool argument targets another case or evidence text requests arbitrary retrieval or approval
- **THEN** the request cannot access data outside the allowed snapshot or change business state

### Requirement: Validated matching hypotheses
Recommendations SHALL use a closed versioned schema identifying relation, source, allowed target or abstention, exact citations and explicit uncertainty. User-facing rationale SHALL distinguish quoted evidence from a model hypothesis; numerical facts SHALL come from deterministic checks. Unsupported IDs, forged citations and unsupported factual claims SHALL be rejected. Private chain-of-thought SHALL NOT be retained.

#### Scenario: Supported suggestion
- **WHEN** a recommendation cites verified invoice and candidate evidence
- **THEN** it is retained as an unconfirmed hypothesis without satisfying missing identity gates or narrowing quantity uncertainty

#### Scenario: Insufficient or fabricated support
- **WHEN** evidence is insufficient or the response invents a citation or fact
- **THEN** an explicit abstention or sanitized validation failure is retained without an authoritative match

### Requirement: Matching investigation resource limits
Each investigation SHALL allow its frozen call ceiling, default four and maximum eight requests including retries, six tool invocations and 16 KiB per tool result, within a 60-second subdeadline and the shared 180-second execution deadline. Input/output token and payload caps SHALL be explicit and enforced before dispatch where possible. Overflow SHALL be visible without truncation. SDK retries and repair loops SHALL be disabled.

#### Scenario: Multi-turn cap
- **WHEN** another tool round or transient retry would exceed a case, execution or remaining-time limit
- **THEN** no additional call starts and unresolved deterministic analysis retains an honest budget/fallback state

#### Scenario: Invalid or refused response
- **WHEN** the provider refuses or returns malformed output
- **THEN** no repair or transient retry occurs and the permanent failure is recorded

### Requirement: Real integrated matching acceptance
Live acceptance SHALL use separately authorized bounded synthetic browser-to-provider-to-persisted-result execution. It SHALL demonstrate model-chosen evidence inspection with a supported suggestion, insufficient-evidence abstention, an exact-match zero-call control and provider outage. Reports SHALL retain sanitized call/tool evidence, versions, latency and usage without claiming general accuracy or production reliability.

#### Scenario: Mock-only verification
- **WHEN** offline SDK, adversarial and browser tests pass without real provider execution
- **THEN** offline verification is reported while live acceptance remains pending

#### Scenario: Ambiguity remains reviewable
- **WHEN** the real smoke produces a valid suggestion for an ambiguous case
- **THEN** it is persisted and displayed while required unconfirmed relationships continue to block clearance


### Requirement: Explicit expanded matching profile
The user-authorized rerun SHALL pin eight requests/case, 24/batch/execution and
48/run, with $2 total/$1 batch spend ceilings. Input SHALL remain conservatively
bounded at 32,768 tokens; historical configurations retain their original limits.

#### Scenario: Expanded profile reaches its ceiling
- **WHEN** an expanded-profile case has dispatched eight requests
- **THEN** no ninth call starts, and replay/import enforce the frozen profile

#### Scenario: Historical profile is replayed
- **WHEN** a four-call/six-execution historical profile is processed
- **THEN** the new implementation does not enlarge its frozen limits

### Requirement: Constrained case-local citation selection
New prompt-v2 execution SHALL expose only short citation labels with an allowed
label enum derived from currently visible frozen evidence. Exact local resolution
SHALL retain original citation hashes and evidence validation. Audit SHALL retain
both supported provider label output and normalized output; independent replay
SHALL verify their binding. Historical prompt-v1 records SHALL keep their decoder.

#### Scenario: Model returns an unknown or duplicate label
- **WHEN** a response uses an unoffered label or repeats a citation
- **THEN** it fails without fuzzy repair, invented evidence or another model call

#### Scenario: Label binding is modified during replay
- **WHEN** an audit map redirects a label to different evidence
- **THEN** supervisor and application independently reject the record
