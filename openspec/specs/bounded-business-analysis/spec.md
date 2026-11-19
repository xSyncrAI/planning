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

### Requirement: Verified batch reconciliation snapshot
Reconciliation SHALL consume a closed, versioned immutable batch snapshot with an explicit invoice registry, rejection state and completeness declaration. Every entry SHALL correlate verified extraction and deterministic matching evidence to organization, batch, case, request and revisions. Conflicting reference snapshots, duplicate case entries and evaluation metadata SHALL be rejected. Local completeness assertions SHALL NOT establish production authority.

#### Scenario: Tampered matching
- **WHEN** a supplied link, candidate set or effective value differs from evidence replay
- **THEN** reconciliation rejects completion rather than accepting the serialized assertion

#### Scenario: Incomplete registry
- **WHEN** the registry is explicitly incomplete
- **THEN** shared demand and duplicate checks cannot pass from an assumption that omitted invoices contribute nothing, while independent invoice arithmetic still executes

### Requirement: Versioned reconciliation observations
Checks SHALL identify immutable Business Pack and rule versions, type, scope, participants, execution state, result, issue categories, compared exact values, tolerance and applicability basis. Completed checks SHALL have pass, fail, unable_to_evaluate or explicit policy not_applicable results; incomplete checks SHALL have no result. Fixture-v0.1 SHALL declare no not_applicable checks. Unknown rule versions SHALL be rejected.

#### Scenario: Missing PO
- **WHEN** invoice arithmetic is supported but the PO is unresolved
- **THEN** arithmetic executes and dependent PO checks complete as unable_to_evaluate with explicit reasons

#### Scenario: Interrupted execution
- **WHEN** execution fails before final validation
- **THEN** no completed result is emitted and no unexecuted check is presented as pass

### Requirement: Reconciliation prerequisite and unsupported checks
Reconciliation SHALL execute fixture-v0.1 section 10 checks for structure, input validation, required fields, currency, supplier/PO/line links and unit compatibility. Known unsupported conditions SHALL fail the detecting check with an unsupported category; dependent checks SHALL be unable_to_evaluate. Independent sufficiently supported checks SHALL execute. Original findings and correction or confirmation lineage SHALL remain inspectable.

#### Scenario: Unit conversion unsupported
- **WHEN** a confirmed line invoices BOX against an EA PO line
- **THEN** unit compatibility fails as unsupported, dependent price and quantity checks cannot treat the units as equal, and invoice-internal arithmetic remains evaluable

#### Scenario: Unsupported PO currency
- **WHEN** the PO currency is EUR and the invoice currency is USD
- **THEN** currency support retains the unsupported reference finding, price comparison is unable_to_evaluate, and supported quantity checks remain independent

### Requirement: Exact invoice arithmetic and price comparison
Rules SHALL use exact decimals, fixture-v0.1 zero tolerances and sufficient precision for bounded sums and products. Line arithmetic SHALL round quantity times unit price to two decimals using ROUND_HALF_UP. Invoice total arithmetic SHALL sum stated line amounts plus tax and shipping minus discount. Unit price comparison SHALL require confirmed links, compatible units and known USD currencies. Missing amounts SHALL NOT default to zero.

#### Scenario: Rounding each line
- **WHEN** two lines each contain quantity 2.5 and price 0.0500 with stated amounts 0.13
- **THEN** both line checks pass and their stated sum is 0.26 rather than a once-rounded 0.25

#### Scenario: Offsetting line errors
- **WHEN** expected line amounts 200 and 50 are stated as 210 and 40 and the stated invoice total is 250
- **THEN** both line checks fail while invoice total arithmetic passes

#### Scenario: Exact price boundary
- **WHEN** invoice price 100.0001 is compared with PO price 100.0000 under the fixture rule version
- **THEN** price comparison fails without rounding away the difference

### Requirement: Shared cumulative quantity checks
Receipt coverage and PO ceilings SHALL compare shared PO-line demand against trustworthy eligible receipt sums and ordered quantity respectively. Logical receipt keys SHALL count once. Rejected records SHALL be excluded from demand. Confirmed, potential and unbounded demand SHALL follow fixture-v0.1 sections 12.3–12.6. Checks SHALL NOT allocate or reserve quantities or sum potential demand across candidate PO lines.

#### Scenario: Cumulative invoices
- **WHEN** two active confirmed 40-unit invoices share 50 eligible received units
- **THEN** one shared coverage check fails with an exact 30-unit shortfall, both participants and contributing evidence; neither case receives a separate 30-unit exposure

#### Scenario: Coverage differs from ceiling
- **WHEN** confirmed demand is 80, received quantity is 80 and ordered quantity is 60
- **THEN** coverage passes and the independent PO ceiling fails by 20

#### Scenario: Repeated mapping
- **WHEN** two lines of one invoice map to the same PO line
- **THEN** they retain an unsupported repeated-mapping finding, their supported summed quantity contributes once as potential demand, and their own coverage remains unable_to_evaluate

### Requirement: Quantity uncertainty evaluation precedence
For each shared quantity check, an untrustworthy limit SHALL yield unable_to_evaluate. Otherwise confirmed demand exceeding the limit SHALL fail before demand uncertainty is considered. Remaining scoped unbounded demand SHALL yield unable_to_evaluate; confirmed plus potential demand within the limit SHALL pass; other cases SHALL be unable_to_evaluate. Trustworthy empty candidates SHALL affect no PO line, while unknown candidates SHALL retain batch uncertainty.

#### Scenario: Potential demand straddles the limit
- **WHEN** confirmed demand is 40 and potential demand is 30
- **THEN** limits 100, 50 and 35 yield pass, unable_to_evaluate and fail respectively

#### Scenario: Conflicted receipt key
- **WHEN** receipt-key conflicts make the receipt limit untrustworthy
- **THEN** coverage is unable_to_evaluate even if visible demand exceeds visible receipt values

#### Scenario: Unknown quantity with bounded candidates
- **WHEN** a line has unknown quantity and trustworthy candidates on two PO lines
- **THEN** it contributes no numeric zero and blocks otherwise unproven quantity checks on those lines; proven failures survive

### Requirement: Frozen registry duplicate detection
Duplicate detection SHALL compare confirmed supplier and exact case-sensitive invoice number across the declared registry, including rejected records. Amount or PO differences SHALL NOT exclude candidates. A detected candidate SHALL retain possible_duplicate despite other uncertainty. Without a detected candidate, uncertainty SHALL follow fixture-v0.1 section 13 supplier, invoice-number or batch scope. Detection SHALL NOT reject records or apply reviewer dispositions.

#### Scenario: Different amounts and rejected counterpart
- **WHEN** two records share confirmed supplier and exact invoice number but differ in amount and PO, and one is rejected
- **THEN** both retain duplicate-candidate observations and only the active record participates in quantity demand

#### Scenario: Partial identity
- **WHEN** a registry entry has a confirmed supplier and unknown invoice number
- **THEN** other cases of that supplier without proven duplicate candidates receive unable_to_evaluate, while unrelated known suppliers are unaffected

### Requirement: Reconciliation derived provenance
Every accepted comparison and metric SHALL resolve to verified source, correction, confirmation or acyclic derived references within the frozen context. Shared checks SHALL have one stable identity per context, PO line and check type with participating cases and lines. Metrics SHALL preserve exact decimal values and SHALL NOT add overlapping price and quantity exposures or multiply shared shortfalls across cases.

#### Scenario: Invented or cyclic lineage
- **WHEN** a completed result contains a foreign citation, missing participant or cyclic derived reference
- **THEN** final validation rejects completion

#### Scenario: Overlapping metrics
- **WHEN** price variance and unsupported quantity value overlap on the same units
- **THEN** each metric retains its own basis and the result emits no combined exposure total

### Requirement: Standalone reconciliation verification boundary
A bounded credential-free command SHALL emit one validated reconciliation result or a sanitized nonzero failure without application writes or provider calls. It SHALL retain explicit limits, versions, blockers and false production eligibility. Existing diagnostic, skeleton, extraction and matching commands SHALL remain compatible. Offline fixture verification SHALL keep labels outside runtime input and SHALL NOT claim production or held-out acceptance.

#### Scenario: Synthetic walkthrough
- **WHEN** the documented batch example runs without services or provider configuration
- **THEN** it emits correlated versioned checks with zero provider attempts and false production eligibility

#### Scenario: Resource limit
- **WHEN** input, candidate edges or execution exceeds a declared bound
- **THEN** processing fails explicitly without truncation, completed stdout or uncontrolled parser work
