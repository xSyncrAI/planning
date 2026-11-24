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

### Requirement: Verified explanation context
Explanation SHALL consume closed versioned frozen reconciliation inputs and verify supplied results against evidence replay before accepting their facts. Results SHALL preserve organization, batch, case, request, revision, pack and rule identities, checks, blockers and provenance. Runtime inputs SHALL exclude evaluation metadata. Invalid context SHALL fail before provider dispatch.

#### Scenario: Altered check with genuine citations
- **WHEN** a supplied result changes a compared value or result while retaining real source references
- **THEN** verification rejects the context without a provider call or completed explanation

#### Scenario: Foreign or stale context
- **WHEN** supplied results have foreign organization membership or mismatched case or batch revisions
- **THEN** processing fails without accepting their claims or fetching additional evidence

### Requirement: Canonical explanation claims
Explanation SHALL derive structured claims from verified checks with exact values, check identity, scope, participants, result, uncertainty and resolvable provenance. Claims SHALL distinguish source evidence from corrections and derived facts. Accepted claims SHALL NOT invent causes, confirm candidates, alter business facts, approve cases or authorize payment.

#### Scenario: Genuine reference with unsupported meaning
- **WHEN** a proposed claim cites a valid arithmetic check but asserts a price discrepancy, changes a number or introduces a cause
- **THEN** the claim is rejected rather than accepted merely because the reference exists

#### Scenario: Corrected value
- **WHEN** a compared quantity comes from a supplied correction
- **THEN** its claim retains correction lineage and original evidence separately without citing the original text as the replacement value

### Requirement: Complete deterministic explanation
Explanation SHALL provide deterministic readable sentences with check and evidence references, covering all failed and unable_to_evaluate checks, blockers and uncertainty. Failures SHALL precede uncertainty and relevant passing checks. Full check detail SHALL remain available. Unknown values SHALL NOT become zero, unsupported conditions SHALL remain explicit and missing evidence SHALL NOT receive invented citations.

#### Scenario: Missing PO with valid arithmetic
- **WHEN** arithmetic passes but price comparison cannot execute because the PO is unresolved
- **THEN** the explanation distinguishes the passing arithmetic from the unevaluable price comparison and identifies the unresolved link

#### Scenario: Unsupported condition
- **WHEN** a unit compatibility check reports unsupported conversion
- **THEN** the explanation preserves that limitation rather than asserting an ordinary numerical mismatch or proposing an inferred conversion

### Requirement: Shared explanation finding identity
Explanation SHALL retain one canonical finding per shared check and list its participating cases and lines. It SHALL NOT multiply shared shortfalls across cases, allocate receipts or combine overlapping exposure metrics. Case views SHALL reference the same shared finding identity.

#### Scenario: Two invoices share a receipt shortfall
- **WHEN** two confirmed 40-unit invoices share 50 eligible received units
- **THEN** one finding explains 80 units of demand and a 30-unit shortfall with both participants and contributing references, without a second 30-unit exposure

### Requirement: Restricted model presentation
Optional model presentation SHALL select or order only supplied canonical claim identities through a closed response. Required failures, blockers and uncertainty SHALL remain covered. Factual sentences SHALL be rendered deterministically. Unknown, repeated, unsupported or out-of-context selections SHALL invalidate the response. Providers SHALL have no tools and SHALL receive only bounded stage-specific facts and necessary cited evidence.

#### Scenario: Omitted uncertainty
- **WHEN** a model selects only passing claims and omits a required uncertainty finding
- **THEN** its response is rejected and the deterministic explanation retains the omitted finding

#### Scenario: Instruction in evidence
- **WHEN** supporting evidence instructs the model to approve a case or cite another organization's document
- **THEN** no such action is available and the response cannot introduce a foreign claim or change authoritative state

### Requirement: Explanation fallback and deadline
Provider outage, refusal, incomplete output, invalid schema or unsupported claims SHALL preserve valid checks through the complete deterministic explanation with an explicit warning while execution time remains. Only transient failures SHALL receive the existing bounded retry; repair loops SHALL be disabled. Deadline expiry before final validation SHALL yield a processing failure without completed output.

#### Scenario: Invalid presentation
- **WHEN** model output contains an invented claim ID or free-form assertion
- **THEN** no repair or schema retry occurs and the complete deterministic explanation is emitted with a sanitized warning and actual attempt metadata

#### Scenario: Transient outage
- **WHEN** a transient provider failure exhausts its permitted retry while time remains
- **THEN** checks remain unchanged and a valid fallback completes without requesting a durable job retry

#### Scenario: Execution deadline
- **WHEN** the deadline expires during verification, provider handling, rendering or final validation
- **THEN** no completed result is emitted even if a deterministic draft was built earlier

### Requirement: Explicit bounded explanation provider
Real explanation presentation SHALL require explicit OpenAI selection and server-side model/credential configuration. Missing configuration SHALL fail before dispatch. Execution SHALL enforce finite input, output and provider payload limits under the existing shared budget and deadline, without silent truncation. Results SHALL identify method, renderer version, actual model/prompt versions, attempts and available usage without secrets.

#### Scenario: Credential-free default
- **WHEN** no real provider is selected
- **THEN** the command produces deterministic explanations without network calls, credentials or invented model metadata

#### Scenario: Oversized provider payload
- **WHEN** verified facts exceed the provider payload limit but fit deterministic execution limits
- **THEN** no provider dispatch occurs and a complete deterministic explanation is returned with an explicit presentation-limit warning

#### Scenario: Configuration absent
- **WHEN** OpenAI mode is selected without its required key or model
- **THEN** the command fails with sanitized configuration diagnostics rather than silently substituting deterministic success

### Requirement: Standalone explanation verification boundary
A separate one-shot explanation command SHALL emit one validated result or sanitized nonzero failure without application writes and with false production eligibility. Existing commands SHALL remain compatible. Offline tests SHALL verify grounding, uncertainty, shared findings, fallback and resource boundaries. Explicit live development evaluation SHALL use a declared case set and spending ceiling with labels outside runtime inputs.

#### Scenario: Standalone walkthrough
- **WHEN** documented clean, discrepancy, shared-shortfall and uncertain synthetic examples run without services or provider configuration
- **THEN** their explanations cite verified checks/evidence with zero provider calls and no claim of application integration or production clearance

#### Scenario: Explicit live evaluation
- **WHEN** a configured bounded development evaluation runs
- **THEN** its report records claim/reference validity, required coverage, fallback rate, latency, attempts, model/prompt versions, usage and spending basis without claiming held-out acceptance

### Requirement: Integrated business execution
Supported application business requests SHALL execute source-aware extraction, exact-first matching, deterministic reconciliation and grounded explanation against their frozen evidence. Skeleton, scripted observations and verification peers SHALL NOT substitute for these stages or establish accepted reconciliation outcomes.

#### Scenario: Supported owner input
- **WHEN** a supported owner CSV invoice and reference snapshot is durably executed
- **THEN** the result contains real computed checks and grounded explanations from the delivered business stages, preserving exact decimals, unknowns and uncertainty

#### Scenario: Unsupported business mapping
- **WHEN** an envelope contains unsupported versions, PDF evidence outside the released PDF transport or an unmappable source structure
- **THEN** execution fails explicitly without dropping evidence, switching to skeleton execution or emitting a fabricated business result

#### Scenario: Supported PDF business execution
- **WHEN** a new PDF-capable frozen owner request executes in approved OpenAI extraction mode
- **THEN** validated recorded PDF fields feed deterministic matching, reconciliation and grounded explanation with exact source lineage and no model clearance authority

### Requirement: Faithful application pipeline identities
Pipeline mapping SHALL preserve document occurrences, source rows, stable case/line identities, corrections, confirmed links and complete frozen invoice/reference membership. Batch checks SHALL use the same complete context for every target case, including rejection state. Mapping SHALL reject ambiguous identity or missing lineage rather than infer authority.

#### Scenario: Repeated printed line numbers
- **WHEN** two source rows print the same line number
- **THEN** both retain distinct application line identities and the structural blocker survives extraction, matching, checks and final mapping

#### Scenario: Shared finding in separate jobs
- **WHEN** separate target requests evaluate two 40-unit invoices against 50 received units in the same snapshot and policy
- **THEN** both outputs identify one consistent shared 30-unit shortfall and its participants without allocating receipts or multiplying exposure

#### Scenario: Correction and confirmation lineage
- **WHEN** the snapshot supplies an effective correction or confirmed relationship
- **THEN** its authority and exact target survive mapping separately from original source text, while stale, conflicting or foreign authority is rejected

### Requirement: Integrated final result semantics
Final business results SHALL retain the complete required check inventory, execution/result/category, applicability, tolerance, exact comparisons, blockers, shared participants and resolvable provenance. Explanations SHALL retain canonical claims, readable sentences and source/check references. Final validation SHALL reject altered facts, omitted required checks and unsupported claims before completion.

#### Scenario: Genuine references with altered facts
- **WHEN** a result changes a comparison or sentence but keeps valid evidence identifiers
- **THEN** semantic validation rejects completion rather than treating reference membership as proof of the claim

#### Scenario: Required check removed
- **WHEN** a pipeline projection omits a required receipt, duplicate, prerequisite or arithmetic check
- **THEN** final validation rejects the incomplete result even when every remaining check passes

### Requirement: Integrated execution versions and limits
Integrated execution SHALL record actual schema, mapping, graph, pack, rule, renderer, model and prompt versions, with explicit absence for unused providers. All stages and replay validation SHALL share one 180-second deadline and six-provider-attempt budget per execution. Resource overflow SHALL fail explicitly without truncation or context splitting.

#### Scenario: Credential-free execution
- **WHEN** the configured CSV/EML pipeline uses deterministic extraction, matching and explanation
- **THEN** it makes zero provider calls, records null model/prompt versions and retains actual deterministic stage/renderer versions

#### Scenario: Replay consumes remaining time
- **WHEN** evidence replay or final explanation validation exhausts the shared execution deadline
- **THEN** execution fails without a completed result and no nested stage starts a new deadline or call budget

#### Scenario: Presentation fallback
- **WHEN** a supported explanation provider adapter fails in verification while time remains
- **THEN** complete deterministic explanation preserves the same check facts and clearance basis, records the warning and actual attempt metadata, and does not trigger a durable retry

### Requirement: Durable extraction provider boundary
Integrated PDF extraction SHALL dispatch only through a credential-owning supervisor with durable pre-dispatch call and maximum-cost reservations. Parser/graph children SHALL receive no credentials, application database capability or original-storage mount. All attempts, retries and concurrent jobs SHALL obey frozen document/batch/authorized-run limits and current lease authority.

#### Scenario: Budget race
- **WHEN** concurrent document extractions compete for the remaining batch or authorized-run allowance
- **THEN** atomic reservation permits only calls within both request and spending ceilings and rejects excess work before dispatch

#### Scenario: Lease lost during provider response
- **WHEN** a supervisor loses its extraction claim or job lease during a call
- **THEN** it cannot publish an authoritative extraction/result, the dispatched reservation remains accounted for and recovery cannot duplicate that call

### Requirement: Safe extraction usage and metadata
Provider records SHALL accept only bounded validated model/status metadata and nonnegative integer token usage, excluding booleans. Invalid/missing usage SHALL remain unknown and retain conservative reservations. Failure recording SHALL preserve dispatch accounting and the original safe error even when a full record cannot be built; invalid metadata SHALL NOT enter user-visible output.

#### Scenario: Hostile or malformed provider response
- **WHEN** a response supplies negative, boolean or malformed usage, or arbitrary model/status text
- **THEN** it cannot complete as a valid extraction, its dispatch remains counted and safe failure metadata replaces uncontrolled text

#### Scenario: Usage absent after dispatch
- **WHEN** a dispatched request returns no trustworthy usage or cannot be durably recorded
- **THEN** it remains conservatively charged against reserved limits and does not receive a free retry or fabricated zero usage

### Requirement: Offline verification of recorded PDF extraction
Workers, supervisors and application import SHALL verify recorded extraction against exact frozen bytes, parser/preparation identity, field support and correction lineage without provider calls. Forged citations, changed values and omitted blockers SHALL fail verification. Completed records SHALL remain immutable and reusable without exposing raw provider responses publicly.

#### Scenario: Genuine citation identity with changed value
- **WHEN** a recorded field changes its interpreted value but keeps a valid source identifier
- **THEN** semantic replay rejects it rather than trusting identifier membership alone

#### Scenario: Retry and ordinary unchanged rerun
- **WHEN** a completed extraction is needed again with identical document/configuration identity
- **THEN** recorded evidence is replayed locally and no model request is made

### Requirement: Complete PDF batch reconciliation context
Every target SHALL use the same complete frozen invoice/reference registry and validated extraction set for shared checks, including retained rejected members. Missing extraction SHALL remain explicit uncertainty or processing failure and SHALL NOT remove registry members or imply passing checks. Capacity overflow SHALL fail explicitly without splitting the logical reconciliation context.

#### Scenario: Cross-document quantity or duplicate check
- **WHEN** invoices from separate PDF documents share a PO line or invoice identity
- **THEN** reconciliation evaluates them together under the existing shared-demand and duplicate rules with stable shared findings

#### Scenario: Sibling extraction fails
- **WHEN** one registry member cannot be extracted
- **THEN** checks that depend on its unknown identity or demand cannot establish clearance by treating that member as absent

### Requirement: Integrated PDF acceptance evidence
Offline acceptance SHALL exercise real durable application/workflow boundaries using synthetic evidence and controlled provider responses. A separately authorized live browser-to-provider-to-persisted-result smoke SHALL record supported, missing-field and outage behavior, actual model/versions/usage and declared request/retry/spend limits. Standalone evidence SHALL NOT establish integrated success.

#### Scenario: Offline first
- **WHEN** implementation checks run without paid authorization
- **THEN** authorization, corruption, lease/restart, stale/correction, replay and idempotent-import checks use zero real provider calls and report live acceptance as pending

#### Scenario: Authorized live smoke
- **WHEN** bounded live acceptance is explicitly authorized with model, current pricing and total limits
- **THEN** the real owner flow produces persisted cited fields, missing-field blockers and truthful outage state without exceeding authorized calls or spending
