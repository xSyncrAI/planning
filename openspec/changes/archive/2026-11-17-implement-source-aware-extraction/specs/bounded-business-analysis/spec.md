# Spec Delta

## ADDED Requirements

### Requirement: Source-aware extraction snapshot
Extraction SHALL consume a closed, versioned, immutable evidence snapshot with organization, request, revision, document and occurrence identities, content hashes and source records. References SHALL resolve only within that snapshot. Local snapshots SHALL NOT confer production retrieval or business-write authority. Runtime inputs SHALL exclude evaluation labels and expected provenance.

#### Scenario: Altered or foreign evidence
- **WHEN** bytes do not match their manifest hash or a citation names a document outside the snapshot
- **THEN** extraction rejects completion without accepting that evidence or fetching another document

#### Scenario: Labels supplied as input
- **WHEN** a snapshot includes expected fields, expected citations or evaluation metadata
- **THEN** closed input validation rejects it before provider dispatch

### Requirement: Supported invoice extraction coverage
Extraction SHALL support fixture-v0.1 invoice headers and lines from normalized CSV and P1/P2 text-layer PDFs. PDF support SHALL be limited to one invoice, one unrotated page, no images and at most five lines. Unsupported formats or shapes SHALL produce explicit limitations without inventing fields or silently truncating content.

#### Scenario: Five-line variant invoice
- **WHEN** a supported P2 invoice contains five printed lines
- **THEN** extraction preserves each printed line number and all available header and line fields with source references

#### Scenario: Unsupported PDF or TXT
- **WHEN** evidence is image-only, multipage, rotated, exceeds the supported line count or uses the unsupported TXT layout
- **THEN** extraction reports the unsupported condition, retains evidence identity and prevents eligibility without dispatching additional per-page operations

### Requirement: Reuse normalized evidence
Extraction SHALL reuse validated normalized CSV values, findings and exact record/column citations. Canonical single-part plain-text EML SHALL retain available metadata, body and reproducible header or Unicode-span references. Neither filenames nor email statements SHALL establish business identity, approval authority or missing invoice values.

#### Scenario: Known invalid CSV field
- **WHEN** normalized quantity is unknown because its raw value has excess precision
- **THEN** extraction preserves its raw value, finding and CSV location without model reinterpretation or coercion

#### Scenario: Email claims approval
- **WHEN** a canonical email requests invoice approval
- **THEN** its contents remain attributable supporting evidence and cannot authorize a decision or fill an absent required invoice field

### Requirement: Verified extraction citations
Every accepted extracted value SHALL retain its exact supporting source text, field path, method and document identity. PDF references SHALL identify a page and a verifiable value location; boxes are optional. Citation validation SHALL check both location resolution and support for the interpreted value. Missing values SHALL NOT receive invented citations.

#### Scenario: Real text cited for the wrong value
- **WHEN** a response cites a document's invoice date as support for its invoice total
- **THEN** reference validation rejects that extraction without a model repair call

#### Scenario: Formatted source amount
- **WHEN** source text is `$4,000.00` and its interpretation is unambiguously 4000
- **THEN** extraction retains that exact raw text and location alongside the canonical decimal value

### Requirement: Deterministic field findings
Validation SHALL apply fixture-v0.1 types, domains, capacities and meaningful scales using exact decimals. It SHALL retain raw values and all applicable missing, malformed, precision, range, unsupported and uncertainty findings. Invalid values SHALL remain unknown without rounding, truncation, inferred defaults or loss of valid sibling fields.

#### Scenario: Missing tax and excess-precision quantity
- **WHEN** tax is absent and quantity is `40.0001`
- **THEN** both typed values remain unknown, tax is not zero, quantity retains its precision finding and valid invoice identifiers remain usable

#### Scenario: Multiple violations
- **WHEN** a negative amount also exceeds supported capacity
- **THEN** both unsupported-negative and out-of-range findings remain attributable to the original value

### Requirement: Invoice structure and field blockers
Validation SHALL preserve conflicting headers and repeated printed line numbers as explicit structural findings. It SHALL expose required-field and structural blockers separately from processing failure. Missing, invalid or uncertain required inputs SHALL prevent clearance eligibility while valid independent values remain available. Extraction success SHALL NOT establish production clearance.

#### Scenario: Incomplete but valid response
- **WHEN** a schema-valid response explicitly reports an absent invoice date with no source citation
- **THEN** processing completes with an unknown date and a required-field blocker rather than a provider failure

#### Scenario: Duplicate line numbers
- **WHEN** two distinct source rows print the same line number
- **THEN** both occurrences survive with a structural blocker and neither is silently merged or renumbered

### Requirement: Immutable correction consumption
Extraction SHALL apply only correction records supplied through the trusted snapshot boundary and bound to the current organization, case, input revision and exact field/line target. It SHALL preserve original evidence, correction identity, authority reference and replacement value separately. Replacements SHALL pass the same field validation; stale, conflicting or unattributable corrections SHALL be rejected.

#### Scenario: Corrected quantity
- **WHEN** a current authorized correction replaces an invalid quantity with a valid value
- **THEN** the effective value identifies the correction while the original raw quantity and evidence remain inspectable and are not falsely cited as the replacement

#### Scenario: Stale correction or invalid replacement
- **WHEN** a correction targets another revision or case, lacks authority lineage, or contains an invalid replacement
- **THEN** a stale or unauthorized correction is rejected and an invalid replacement cannot remove its field blocker

### Requirement: Explicit OpenAI extraction mode
Real extraction SHALL require explicit provider selection, server-side `OPENAI_API_KEY` and a configured model. The local extraction command SHALL support the repository-root `.env` with process variables taking precedence. Missing configuration SHALL fail before dispatch with sanitized diagnostics. Keys SHALL NOT enter snapshots, parser processes, results or logs. Credential-free invocations SHALL remain usable without these settings.

#### Scenario: Missing key or model
- **WHEN** OpenAI mode is selected without either required setting
- **THEN** the command reports a configuration error without provider activity or a credential-free success substitution

#### Scenario: Local environment precedence
- **WHEN** the process and root `.env` supply different model settings
- **THEN** the process setting is used and neither credential value is printed

### Requirement: Structured provider failure handling
The real adapter SHALL validate structured output and citations under the existing provider budgets, without hidden SDK retries, tools or repair loops. Refusal, incomplete output, invalid schema and invalid references SHALL yield explicit permanent processing failures. Transient transport, timeout, rate-limit and server failures alone SHALL receive the permitted retry.

#### Scenario: Truncated or refused response
- **WHEN** the provider refuses extraction or returns incomplete output at its output cap
- **THEN** no partial completed extraction is accepted and no schema-repair request is sent

#### Scenario: Transient timeout
- **WHEN** the first extraction attempt times out and sufficient execution time remains
- **THEN** one bounded retry is permitted and both dispatches are counted under the existing attempt budget

### Requirement: Extraction resource and usage bounds
PDF parsing, snapshot loading and provider input/output SHALL have enforced finite limits within the existing execution deadline. Parser timeout SHALL stop and reap the parser. Each extraction operation SHALL have bounded input and output with no silent truncation or unbounded page loop. Actual model, prompt/parser versions, attempts and available token usage SHALL be recorded without secrets.

#### Scenario: Oversized evidence or parser timeout
- **WHEN** evidence exceeds a declared limit or the parser exceeds its remaining time
- **THEN** the operation terminates with a resource limitation and no uncontrolled parser or provider activity continues

#### Scenario: Actual provider metadata
- **WHEN** a real extraction response is accepted
- **THEN** its execution record identifies the actual returned model, prompt/parser versions, dispatch count and available usage rather than stub metadata

### Requirement: Standalone extraction verification
A separate extraction command SHALL emit a validated extraction result or sanitized failure without persisting jobs, decisions or application records. Offline tests SHALL verify contracts, source support, corrections and failure boundaries without credentials. Live evaluation SHALL be explicit, use synthetic development evidence, keep labels outside execution and report accuracy, provenance validity, blockers, latency, attempts and usage.

#### Scenario: Offline compatibility
- **WHEN** existing diagnostic and skeleton commands and tests run without credentials
- **THEN** their existing contracts remain valid and no model call is made

#### Scenario: Small live evaluation
- **WHEN** an explicitly configured live evaluation runs with a selected model and recorded spending ceiling
- **THEN** the evaluator dispatches only its bounded synthetic development set, separately scores outputs against labels and records model/version, counts, usage, pricing basis and quality failures without claiming held-out acceptance or production clearance
