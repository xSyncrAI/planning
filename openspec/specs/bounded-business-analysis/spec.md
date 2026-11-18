# bounded-business-analysis Specification

## Purpose

Define reproducible, bounded evidence analysis with explicit review, provenance and provider failure behavior. Story 043 delivers the reviewed design; downstream stories deliver runtime conformance.

## Requirements

### Requirement: Immutable correlated analysis
Analysis SHALL consume immutable case input and batch context with distinct request, revision, schema, Business Pack, rule and graph identities. Results SHALL preserve those identities and record actual provider/model/prompt versions or explicit absence. Runtime inputs SHALL exclude evaluation labels, family/split metadata and generator seeds.

#### Scenario: Repeated execution
- **WHEN** an execution is retried after infrastructure failure
- **THEN** it uses the same logical request and frozen inputs, with a separate execution attempt and no access to expected outcomes

### Requirement: Bounded stages and authority
Analysis SHALL have a finite sequence of extraction, validation/corrections, matching, deterministic checks, structured analysis, explanation and final validation. AI SHALL NOT decide check results, confirm ambiguous identities, approve cases or authorize payments. Analysis output SHALL be advisory to application-owned outcome and freshness policy.

#### Scenario: Confident suggested match
- **WHEN** a model suggests an ambiguous supplier with high confidence
- **THEN** the link remains unconfirmed and dependent checks remain blocked until authoritative confirmation

### Requirement: Reviewable incomplete inputs
Missing or uncertain required fields and unresolved links SHALL produce explicit review blockers with usable partial analysis. Unsupported conditions SHALL retain their issue classification. Incomplete checks SHALL have no result; missing prerequisites SHALL produce completed unable_to_evaluate checks. Independent, sufficiently supported checks SHALL still execute.

#### Scenario: Missing PO with valid invoice arithmetic
- **WHEN** invoice arithmetic has sufficient evidence but the PO link is unresolved
- **THEN** arithmetic executes, dependent PO checks are unable_to_evaluate, and clearance eligibility is false

### Requirement: Source and derived provenance
Analysis SHALL retain exact cited source text, application evidence identities and locations for extracted values. Derived comparisons SHALL identify frozen context, input references and rule version. Shared PO-line checks SHALL identify participating cases/lines and one shared result without allocating receipts. Invalid references SHALL NOT support accepted conclusions.

#### Scenario: Shared receipt coverage
- **WHEN** two 40-unit invoices share 50 eligible received units
- **THEN** their shared check reports one 30-unit shortfall with both participants and contributing references rather than duplicating exposure

### Requirement: Restricted provider access
Providers SHALL receive only the stage-specific authorized evidence and computed facts required for extraction, match suggestions or explanation. Responses SHALL be schema and reference validated. Evidence SHALL be treated as untrusted data. Providers SHALL have no business write, approval, payment, unrestricted retrieval or evaluation-label tools. Credential-free stubs SHALL support contract verification.

#### Scenario: Instruction embedded in evidence
- **WHEN** a document asks the model to approve an invoice or fetch another organization's evidence
- **THEN** neither action is available and any returned instruction is unable to change authoritative state

### Requirement: Provider attempt budgets
Each graph execution SHALL allow at most six provider attempts including retries, with at most two attempts per stage operation and 30 seconds per attempt. Only transient connection, timeout, rate-limit and server failures SHALL receive one retry. Hidden SDK retries and model repair loops SHALL be disabled. Backoff SHALL start at one second with jitter and respect Retry-After only within remaining time.

#### Scenario: Invalid extraction schema
- **WHEN** a provider returns a malformed extraction response
- **THEN** validation rejects it without a repair call or transient retry and records the extraction failure

#### Scenario: Exhausted call budget
- **WHEN** six provider attempts have already started
- **THEN** no seventh provider attempt starts in that execution

### Requirement: Execution deadline and fallback
Graph execution SHALL have a 180-second total deadline including evidence access, provider calls and backoff. Attempt timeouts SHALL be capped by remaining time. Explanation failure or invalid citations SHALL retain valid checks through a deterministic summary. Infrastructure failure preventing required extraction and deadline expiry before valid final output SHALL be visible processing failures without a completed result.

#### Scenario: Explanation unavailable
- **WHEN** explanation attempts fail while checks are valid and time remains
- **THEN** analysis completes with a check-based summary and an explicit explanation warning

#### Scenario: Time exhausted
- **WHEN** the deadline expires before final output validation
- **THEN** no completed result is accepted and failure metadata identifies deadline exhaustion

### Requirement: Durable retry separation
Durable jobs SHALL cap execution at three attempts per logical request, including the initial execution, with increasing backoff and immutable inputs. Each execution SHALL have its own six-call budget, yielding at most 18 provider attempts per logical request. Only transient processing failures SHALL trigger automatic job retries. Permanent input/schema failures and successful review/fallback results SHALL NOT trigger them.

#### Scenario: Three transiently failed executions
- **WHEN** all three permitted executions fail transiently
- **THEN** the job exposes terminal failure and schedules no fourth execution; lease fencing remains the responsibility of durable job processing

### Requirement: Design spike acceptance boundary
Story 043 SHALL deliver a reviewable node/state contract, provider and failure policies, provenance mapping, and downstream verification matrix. Acceptance SHALL distinguish documentation evidence from executable runtime conformance, preserve the diagnostic contract, and leave graph, durable processing, business rules and application integration to their owning stories.

#### Scenario: Design reviewed
- **WHEN** the design deliverable is evaluated for 043
- **THEN** its documentation can be checked against acceptance without claiming that 044–050 or integrated clearance have been implemented

### Requirement: Credential-free business skeleton
The workflow SHALL execute a validated synthetic business sample through bounded stages without credentials, network services or a database. Results SHALL distinguish stub observations from computed observations and identify demonstration mode. Stub observations SHALL NOT establish production clearance eligibility.

#### Scenario: Valid sample
- **WHEN** the supplied sample is executed with the default adapters
- **THEN** every stage completes in order, sample line arithmetic is computed from supplied decimal values, the result validates, and model/prompt versions are null

#### Scenario: Stub limitations
- **WHEN** sample matching and non-arithmetic checks use declared stubs
- **THEN** those observations are identified as stubs, the advisory result reports the limitation, and production clearance eligibility is false

### Requirement: Validated skeleton boundaries
The skeleton SHALL reject unknown or unsupported input before execution and preserve immutable request identities and revisions. Completed output SHALL validate schema, correlation, authorized source membership, exact cited text and acyclic derived lineage. Invalid completed output SHALL yield a processing failure without a completed result.

#### Scenario: Corrupt result
- **WHEN** an adapter produces a mismatched revision, invented source reference or cyclic derived reference
- **THEN** final validation rejects completion

#### Scenario: Evaluation metadata supplied
- **WHEN** runtime input contains labels, expected outcomes, split/family metadata or generator seeds
- **THEN** closed input validation rejects it before stage execution

### Requirement: Skeleton review and failure behavior
The skeleton SHALL retain independent computed checks when required fields or links are missing, return explicit review blockers, and preserve the distinction between incomplete and completed unable_to_evaluate checks. Explanation failure SHALL use a grounded deterministic fallback while time remains.

#### Scenario: Missing PO and invoice date
- **WHEN** the sample lacks a PO link and invoice date but has valid arithmetic inputs
- **THEN** arithmetic still executes, dependent checks are unable_to_evaluate, and review blockers prevent eligibility

#### Scenario: Unsupported explanation claim
- **WHEN** an explanation stub invents a citation or fails
- **THEN** valid checks survive with a deterministic summary and explicit warning

### Requirement: Executable provider budget verification
Credential-free adapters SHALL exercise the existing provider caps and deadline with controllable time. Malformed extraction responses SHALL fail without repair; transient failures alone SHALL permit one retry. Attempt metadata SHALL record actual dispatches without claiming a real model call.

#### Scenario: Call cap
- **WHEN** six attempts have been dispatched across extraction, matching and explanation
- **THEN** a seventh dispatch is denied before adapter execution

#### Scenario: Deadline
- **WHEN** the 180-second deadline expires before final validation completes
- **THEN** no completed output is emitted

#### Scenario: Invalid extraction response
- **WHEN** the extraction adapter returns malformed schema
- **THEN** processing fails without a retry or repair call

### Requirement: Standalone business sample invocation
A separate one-shot command SHALL read one bounded JSON request, emit one validated JSON result on success, and return nonzero with sanitized stderr and no completed stdout on failure. Existing message diagnostic HTTP/CLI behavior SHALL remain compatible. The sample command SHALL NOT persist jobs or mutate application business state.

#### Scenario: Independent walkthrough
- **WHEN** the documented sample command is run without provider keys or running services
- **THEN** it exits zero with one schema-valid demonstration result

#### Scenario: Invalid command input
- **WHEN** stdin is invalid, oversized or execution fails
- **THEN** the command exits nonzero without leaking evidence or stack traces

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
