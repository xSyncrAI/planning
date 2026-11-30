# analysis-persistence Specification

## Purpose

Define durable analysis context and execution ownership so accepted case outcomes remain reproducible across reruns, concurrent decisions, changed batch evidence and worker failures without granting workflows business authority.

## Requirements

### Requirement: Immutable analysis inputs
Each analysis request SHALL identify immutable case input, batch context, rules, schema and Business Pack versions. Frozen batch context SHALL preserve reference records, eligible-receipt inputs, the invoice registry including rejection state, and candidate links with confirmation state. Later writes SHALL NOT mutate prior analysis inputs.

#### Scenario: New receipt during analysis
- **WHEN** a receipt is added while an earlier analysis is running
- **THEN** a new context version represents that evidence and the earlier request still reproduces its original receipt context

### Requirement: Independent revision dimensions
Case input revision, batch context version, request/run identity and case concurrency version SHALL remain distinct. An unchanged rerun SHALL create a new run without falsely changing inputs or making an accepted current analysis stale.

#### Scenario: Unchanged rerun fails
- **WHEN** a rerun uses unchanged case inputs, context and rules but fails
- **THEN** the failed processing attempt remains visible and the earlier accepted current analysis remains available with unchanged closure eligibility

### Requirement: Durable dispatch and idempotent import
Request creation and active-case assignment SHALL commit atomically before dispatch. Retries SHALL use the same request identity and payload. Result acceptance SHALL validate request, input/context versions and current authoritative case state, import once, and commit case/history changes atomically without holding a transaction across network calls.

#### Scenario: Late result after correction
- **WHEN** an older result arrives after a case correction or context change
- **THEN** it remains historical and cannot replace the current accepted result or close the case

#### Scenario: Repeated import
- **WHEN** the same accepted result is imported again
- **THEN** it creates no duplicate outcome or history effects

### Requirement: Shared checks and participation
A shared quantity check SHALL have one result for its analysis context, PO-line scope and check type, with explicit participating cases and lines. It SHALL retain confirmed, potential and unbounded demand information without allocating or reserving receipts.

#### Scenario: Two invoices exceed receipts
- **WHEN** two 40-unit invoices share a PO line with 50 eligible units received
- **THEN** both cases reference the same 30-unit shortfall rather than reporting two independent 30-unit exposures

### Requirement: Independent state dimensions
Storage SHALL distinguish processing, freshness, check execution, completed check result, issue category and business outcome. Previous clearance SHALL remain history when inputs change; rejection SHALL take precedence independently of processing success. Final public API vocabulary SHALL be aligned with story 008.

#### Scenario: First run fails
- **WHEN** a case's first analysis fails before a required check completes
- **THEN** the case remains pending, processing failure is visible and the incomplete check has no pass or ordinary fail result

### Requirement: Rejection changes shared context
Rejection SHALL preserve the invoice in detection history while excluding its demand from a new affected context. Affected cases SHALL become stale until evaluated against the new context. Rejecting one case SHALL NOT automatically resolve another case's duplicate issue.

#### Scenario: Duplicate rejected while pending
- **WHEN** an authorized reviewer rejects a pending duplicate
- **THEN** the rejection remains authoritative, late results cannot reopen it and the retained case still requires its own applicable duplicate resolution

### Requirement: Fenced durable workflow execution
Jobs SHALL persist request identity, immutable input, attempts, scheduling, current lease ownership and final result or failure. Only the current valid lease holder SHALL update progress or commit execution output. Retries SHALL be bounded, and execution SHALL NOT perform payment or reviewer decisions.

#### Scenario: Expired worker returns
- **WHEN** a worker loses its lease and later returns after a replacement attempt has claimed the job
- **THEN** its progress and result writes are rejected and the replacement attempt remains authoritative

### Requirement: Design acceptance evidence
Story 005 SHALL deliver a consistent ERD, data dictionary, reference DDL and ownership/verification matrix covering identity, intake, evidence, cases, analysis, decisions and audit. Reference DDL SHALL be checked in an isolated PostgreSQL environment; it SHALL NOT constitute migration rollout or runtime feature completion.

#### Scenario: Design handed to migration story
- **WHEN** 005 is submitted for review
- **THEN** reviewers can trace the schema to acceptance and fixture interfaces, inspect PostgreSQL verification evidence and distinguish unresolved owner alignment from verified design behavior

### Requirement: Owner analysis command authority
Analysis start and rerun commands SHALL require current owner session, organization membership and CSRF authority at publication and replay. Missing or foreign resources SHALL disclose no foreign metadata.

#### Scenario: Reviewer starts analysis
- **WHEN** a reviewer, viewer or client submits an otherwise valid start command
- **THEN** it is forbidden and no case, request or delivery is created

#### Scenario: Authority removed before retry
- **WHEN** an owner's membership is revoked before replay
- **THEN** replay is denied without exposing the stored receipt

### Requirement: Proven owner-upload origin
This slice SHALL accept only batches and included evidence with authoritative persisted owner-upload provenance. Client-origin, mixed and unclassified inputs SHALL be rejected on start and rerun; neither null client metadata nor a caller flag SHALL establish origin. Client-start eligibility remains deferred until a separate 033 integration update.

#### Scenario: Unsupported origin
- **WHEN** an owner starts or reruns a client-origin, mixed or unclassified batch
- **THEN** the command is denied without publishing cases, requests or deliveries, even if its files are finalized

#### Scenario: Origin proof tampering
- **WHEN** a runtime writer attempts to relabel or relink non-owner evidence as owner-uploaded
- **THEN** protected lineage constraints reject the rewrite and analysis cannot accept the evidence through a forged scope string or null client metadata

#### Scenario: Unprovable legacy origin
- **WHEN** retained records cannot establish the batch and included occurrence origin
- **THEN** migration leaves the evidence unclassified and start remains denied

### Requirement: Processing-ready finalized evidence
Start SHALL use only immutable finalized included membership with current security authority and supported completed normalization/extraction or supported PDF structural preparation with an approved live extraction configuration. Pending, failed or unsupported required interpretation SHALL block the whole command with explicit safe readiness feedback. Missing business fields and structural findings within supported interpretations SHALL remain reviewable rather than fabricated or silently discarded.

#### Scenario: PDF awaits extraction
- **WHEN** a finalized batch contains an included invoice PDF without supported completed extraction or supported structural preparation and approved live configuration
- **THEN** start returns batch_not_ready with no partial cases or requests

#### Scenario: Unsupported or incomplete evidence
- **WHEN** included evidence has failed normalization or an unsupported interpretation profile
- **THEN** the batch remains inspectable and start fails without silently omitting that evidence

#### Scenario: Missing tax and repeated line numbers
- **WHEN** a supported normalized invoice has missing tax or repeated source line numbers
- **THEN** publication preserves unknown tax and all attributable lines and findings without rounding, summing or inventing values

### Requirement: Initial case publication from evidence
Initial start SHALL publish exactly one case per supported normalized invoice source identity or prepared PDF document occurrence, with stable line identities, immutable initial field interpretations (unknown for unextracted PDF business fields), source provenance and complete effective evidence membership. Identical bytes and business identifiers SHALL NOT merge distinct source occurrences. Reads, normalization and finalization SHALL NOT publish these cases.

#### Scenario: Two occurrences of the same invoice
- **WHEN** two finalized supported invoice records have identical business identifiers or document hashes
- **THEN** both retain separate cases and source identities for later duplicate analysis

#### Scenario: Retry inspects initial membership
- **WHEN** a start is replayed and its cases are read
- **THEN** their original case, revision, line and effective membership identities remain unchanged

#### Scenario: Prepared PDF before live extraction
- **WHEN** an owner starts a finalized supported PDF batch with approved live configuration
- **THEN** publication atomically creates stable pending case/technical-line identities and requests without claiming extracted fields, successful checks or clearance

#### Scenario: Identical PDFs uploaded separately
- **WHEN** two admitted PDF documents have identical bytes or printed invoice numbers
- **THEN** each occurrence retains its own case and lines and remains represented in duplicate detection

### Requirement: Atomic batch analysis publication
Batch start SHALL commit its receipt, initial cases/revisions, immutable shared snapshot, per-case requests, active assignments, pending deliveries and attributable history in one transaction. No partial success SHALL be returned. Processing SHALL be queued without fabricated check results or business clearance. Dispatch SHALL occur only after commit in the separate dispatch workflow.

#### Scenario: Failure after first request insertion
- **WHEN** publication fails after one case request is inserted
- **THEN** all new publication effects roll back and a later valid start can publish once

#### Scenario: Workflow unavailable
- **WHEN** application publication succeeds while the workflow service is unavailable
- **THEN** the durable receipt and pending deliveries remain recoverable without a network call in the publication transaction

### Requirement: Batch start idempotency
Start SHALL persist a canonical command identity scoped to organization and batch. Equal retries SHALL return the original receipt and per-case request identities before current-version checks, under current authority. Changed payload under the same key SHALL return idempotency_conflict. A different initial-start key after successful start SHALL conflict rather than create a second initial run.

#### Scenario: Response lost across restart
- **WHEN** an equal start command is retried after commit and API restart
- **THEN** it returns the original receipt and requests without duplicate case, delivery or history effects

#### Scenario: Concurrent distinct starts
- **WHEN** two different start identities compete for the same batch
- **THEN** at most one initial publication commits and the other returns a conflict

### Requirement: Reproducible application request snapshots
Each request SHALL freeze effective case revision and evidence membership, batch context generation, reference versions, invoice registry/rejection state, candidate/confirmed relationships and exact schema, pack, rule and evaluator versions. Historical inputs SHALL remain immutable and independent of mutable dispatch state. Runtime snapshots SHALL exclude evaluation labels, private storage paths and credentials.

#### Scenario: Correction races snapshot publication
- **WHEN** a correction and start or rerun compete
- **THEN** the frozen request represents one complete committed context and revision combination, never mixed pre-edit and post-edit evidence

#### Scenario: Request inspected after later edits
- **WHEN** a case or shared context changes after submission
- **THEN** the earlier request retains its original values, context and versions while current case freshness follows the newer authoritative state

### Requirement: Deliberate case reruns
A new authorized rerun SHALL require expected case and batch context versions and create a new request/run identity using current immutable inputs. Equal same-key retries SHALL replay before version comparison. Unchanged inputs SHALL retain input revision, context identity and accepted freshness; rejected cases SHALL refuse new runs. Superseded requests and deliveries SHALL remain historical.

#### Scenario: Unchanged rerun queued
- **WHEN** an owner submits a new-key rerun against current unchanged inputs
- **THEN** run and concurrency identities advance, processing becomes queued, and accepted outcome, freshness and input revision remain unchanged

#### Scenario: Stale new rerun
- **WHEN** a new-key rerun supplies an outdated expected case or context version
- **THEN** it returns version_conflict with no request or delivery effects

#### Scenario: Replacement while pending
- **WHEN** a current-version rerun supersedes a pending active request
- **THEN** only the new request is active and prior request bytes and delivery history remain intact for dispatch/import fencing

### Requirement: Bounded submission contracts and inspection
Submission SHALL publish closed versioned commands, 202 receipts, bounded request collections and safe error examples. Current authorized readers SHALL recover receipt/request metadata after restart without receiving raw frozen payloads, private paths, credentials or labels. Dependency absence SHALL fail safely without a false receipt. Submission SHALL NOT import results or authorize payment.

#### Scenario: Large batch receipt
- **WHEN** a successful batch contains more requests than one response page permits
- **THEN** its receipt exposes durable counts and a scoped paginated request collection instead of an unbounded embedded array

#### Scenario: Persistence unavailable
- **WHEN** required submission persistence or supported configuration is unavailable
- **THEN** the command returns dependency_unavailable and claims no successful publication

### Requirement: Owner browser analysis start
The owner batch page SHALL submit the released analysis command with current version/configuration and CSRF authority, retain command identity across uncertain retries, and display actual readiness, queued and error state. It SHALL NOT invent completion, imported checks or business outcomes.

#### Scenario: CSV owner batch starts
- **WHEN** an authorized owner starts a finalized supported CSV invoice/reference batch
- **THEN** the browser displays its committed submission identity and queued state and cases are readable from persisted publication

#### Scenario: Deferred PDF blocks browser start
- **WHEN** included PDF evidence lacks supported structural preparation or approved live configuration
- **THEN** the browser shows the server readiness blocker without silently excluding evidence or claiming analysis completion

#### Scenario: Refresh after a lost successful response
- **WHEN** start commits but its response is lost and the owner refreshes the batch page
- **THEN** the browser recovers the durable submission through authorized server inspection and offers its persisted cases without creating another start

#### Scenario: Uncertain command remains unconfirmed
- **WHEN** no committed receipt is yet visible after refresh and an exact uncertain command is retained
- **THEN** an explicit retry uses its original key and payload with fresh CSRF rather than creating a new command or rebinding configuration

#### Scenario: Identity changes during recovery
- **WHEN** the owner signs out or changes user or organization during recovery
- **THEN** retained command state is cleared and late responses cannot repopulate the new context

#### Scenario: Single action starts PDF processing
- **WHEN** an owner starts a prepared supported PDF batch
- **THEN** the existing Start analysis action returns a durable queued receipt without requiring a separate Extract action or waiting for a provider response

### Requirement: Server analysis readiness and configuration
Authorized readiness inspection SHALL expose bounded blockers, current context versions, approved configuration and any committed initial submission without writing business state. Fresh commands SHALL revalidate the selected configuration and context atomically. The browser SHALL obtain configuration from the server rather than hardcoding rule identities.

#### Scenario: Configuration changes after readiness
- **WHEN** an owner starts using a configuration superseded since readiness was fetched
- **THEN** the fresh command returns version_conflict with no partial publication and the browser requests explicit refresh and resubmission

#### Scenario: Historical retry after configuration change
- **WHEN** an identical committed command is retried after the active configuration changes
- **THEN** current authorized replay returns its original receipt and pinned versions without adopting the newer configuration

### Requirement: Explicit immutable policy provisioning
Supported versioned analysis policy SHALL be installed explicitly for the selected organization with immutable definition content and fingerprint. Equal installation SHALL be idempotent; changed content under the same version SHALL conflict. Startup, readiness reads and browser starts SHALL NOT implicitly provision policy or substitute test definitions.

#### Scenario: Missing analysis policy
- **WHEN** no compatible approved configuration is installed
- **THEN** readiness identifies configuration unavailability and a fresh start fails safely without cases, requests or an implicit policy installation

#### Scenario: Definition rewritten under an existing version
- **WHEN** an operator attempts to install changed rule content under an existing immutable version
- **THEN** installation conflicts and prior requests remain reproducible against their original definition

### Requirement: Explicit application business transport
Application dispatch SHALL map verified immutable snapshots to a closed versioned business envelope with request, tenant, case, revision, context, policy and evidence identities. Unsupported versions, capacity or mappings SHALL fail explicitly without omission, coercion or fallback to diagnostics or skeleton execution.

#### Scenario: Frozen CSV application snapshot
- **WHEN** a supported owner request is dispatched
- **THEN** its envelope preserves exact values, unknowns, source occurrences, citations, effective corrections, relationships and complete frozen registry/reference context with verifiable fingerprints

#### Scenario: Unsupported capability
- **WHEN** the workflow lacks the business transport or the snapshot exceeds its supported bounds
- **THEN** safe status identifies capability or capacity failure without sending a skeleton request, truncating context or claiming completed execution

### Requirement: Stable application delivery recovery
Dispatch SHALL persist its canonical mapped envelope before network submission and reuse the request identity and bytes on retries. Short durable claims and expiring ownership fences SHALL protect every delivery transition. No network call SHALL hold a database transaction. Restart SHALL recover pending submission and polling work.

#### Scenario: Acceptance response lost
- **WHEN** workflow acceptance commits but its response is lost and the sync process restarts
- **THEN** retry recovers the same workflow job without a changed envelope or duplicate logical execution

#### Scenario: Claim expires during network wait
- **WHEN** an old sync process returns after its delivery lease expires or is replaced
- **THEN** it cannot publish delivery, processing or import effects, even if its database write waited on a lock

### Requirement: Bounded dispatch and polling failures
Submission retries SHALL use bounded backoff and attempt budgets. Polling SHALL distinguish unavailable status from terminal execution failure, use bounded intervals and an overall observation deadline, and preserve durable diagnostic state. Invalid contracts, identity conflicts and unsupported capability SHALL NOT be retried as transient execution errors.

#### Scenario: Temporary workflow outage
- **WHEN** submission or polling encounters a transient timeout
- **THEN** work is durably rescheduled without invented completion or a new request identity

#### Scenario: Execution fails or observation expires
- **WHEN** workflow reports terminal failure or the observation budget expires
- **THEN** the current request exposes a stable safe processing error without an ordinary business-check failure or changed previous accepted outcome

### Requirement: Validated atomic application result import
Import SHALL validate transport and result versions, fingerprints, request/tenant/case identity, input/context/policy versions and evidence lineage before persisting immutable results. Import effects SHALL commit once with delivery state and attributable history. Conflicting bytes for an already imported request SHALL be rejected without replacing its result.

#### Scenario: Repeated result after crash
- **WHEN** result persistence commits but the sync process crashes before observing success
- **THEN** recovery has no duplicate result, shared check or history effects

#### Scenario: Foreign or corrupt result
- **WHEN** a result has a foreign citation, altered fingerprint, unsupported version or mismatched request or policy
- **THEN** import records safe rejection evidence and cannot mutate accepted case analysis or outcomes

### Requirement: Current authority fences result promotion
Promotion SHALL revalidate the active request, case concurrency and input revisions, shared context, policy and authoritative decision state atomically. Valid late output SHALL remain historical. Processing changes SHALL NOT invalidate their own request fence or overwrite newer edits, decisions or accepted outcomes.

#### Scenario: Correction or rejection races import
- **WHEN** evidence, shared context, policy, active request or an authoritative decision changes before import commits
- **THEN** old output cannot replace the current accepted analysis, close or reopen the case, or clear stale state

#### Scenario: Unchanged rerun fails
- **WHEN** an unchanged rerun fails dispatch, execution or validation
- **THEN** processing failure is visible while the prior accepted analysis, freshness and outcome remain intact

### Requirement: Shared result identity and outcome handoff
Transport and import SHALL preserve shared checks by immutable analysis context, rule, scope and check identity with explicit participants. Processing completion SHALL NOT grant business outcome authority. Only a separately installed application outcome policy SHALL promote validated business results; skeleton and verification-fixture output SHALL never establish clearance.

#### Scenario: Two invoices share a quantity finding
- **WHEN** per-case deliveries carry a shared PO-line finding from the same frozen analysis
- **THEN** import retains one consistent finding and its participants without duplicating exposure or accepting conflicting shared content

#### Scenario: Business policy is not installed
- **WHEN** a valid supported result is stored before the 050 outcome integration is available
- **THEN** execution completion and stored result are inspectable while business outcome and accepted-analysis authority remain unchanged

### Requirement: Scoped owner execution inspection
Authorized application readers SHALL obtain durable pending, running, failed and completed request state with bounded aggregate counts, safe errors and import disposition. The batch workspace SHALL refresh actual server state, retain batch-to-case navigation and distinguish execution completion from accepted business outcomes. Inspection SHALL expose no raw frozen payload, service secrets or private paths.

#### Scenario: Refresh or close browser during execution
- **WHEN** an owner closes the browser and later returns to the batch
- **THEN** execution continued independently and the workspace displays recovered server state rather than fixed queued or simulated completed feedback

#### Scenario: Mixed batch progress and foreign access
- **WHEN** a submission contains pending, completed and failed requests or a foreign reader requests it
- **THEN** authorized inspection shows accurate bounded counts and per-request state, while foreign access discloses no submission metadata

### Requirement: Immutable source hydration authority
Dispatch SHALL hydrate missing evidence only from snapshot-pinned immutable source and correction versions, with current admission/security authority and hash-verified original bytes. It SHALL freeze the complete bundle before submission, reuse it on retry, and recheck evidence authority before sending. Mutable current business values SHALL NOT replace frozen inputs.

#### Scenario: Evidence or lineage is unavailable
- **WHEN** a pinned source version is missing, lineage is ambiguous, bytes fail the frozen hash, or security authority is revoked
- **THEN** dispatch fails closed without manufacturing source data, weakening replay validation or sending unverified evidence

### Requirement: Durable application business jobs
Authenticated business submission SHALL persist the exact supported application envelope and return recoverable job status. Equal request retries SHALL reuse one job; changed content or transport under the same request identity SHALL conflict. Business execution SHALL retain fenced leases, independent renewal, bounded retries and sanitized attempt observations without weakening skeleton isolation.

#### Scenario: Lost acceptance and restart
- **WHEN** a business submission commits but its response is lost and both services restart
- **THEN** application retry recovers the same job and frozen envelope and polling recovers its durable terminal state

#### Scenario: Expired executor returns
- **WHEN** a business executor returns after lease replacement or expiry, including expiry during a lock wait
- **THEN** it cannot commit observations, results or failures against the replacement attempt

#### Scenario: Successful review result
- **WHEN** execution completes with a valid review blocker or deterministic explanation fallback
- **THEN** the job completes without retrying to seek clearance; only transient processing failures receive at most three executions

### Requirement: Versioned integrated result transport
The integrated business contract SHALL identify its transport and mapping versions and retain complete checks, explanations, blockers, provenance and actual execution versions. Unsupported or legacy output SHALL NOT gain outcome authority through a version rewrite. Existing immutable envelopes, historical results and released diagnostic/skeleton contracts SHALL remain inspectable and unchanged.

#### Scenario: Rich result mapping
- **WHEN** a real business result is stored
- **THEN** its exact values, applicability, categories, shared participants, readable explanation references and version metadata remain available without reducing the explanation to identifier lists

#### Scenario: Legacy stored result
- **WHEN** a pre-integration stored result or skeleton/verification result is encountered
- **THEN** it remains historical or unpromoted and cannot be relabeled as an eligible integrated result

### Requirement: Complete clearance policy coverage
Application outcome policy SHALL independently derive required check coverage from the immutable supported policy and input structure. Auto-clearance SHALL require current validated evidence, confirmed required links, no unresolved required blockers, and every required check completed with pass. Missing, duplicate, unknown, failed, unevaluable or incomplete required observations SHALL NOT establish clearance. Model confidence and workflow eligibility flags SHALL grant no authority.

#### Scenario: Empty or partial all-pass result
- **WHEN** a result supplies no checks or omits a required line, invoice, duplicate or shared quantity check while all supplied checks pass
- **THEN** it is rejected as an invalid mapping and cannot become the accepted analysis or overwrite a previous accepted outcome

#### Scenario: Valid unresolved evidence
- **WHEN** complete validated output reports unresolved identity, missing required fields, unsupported units, duplicate candidates or unevaluable receipt coverage
- **THEN** the application accepts a current analysis as awaiting_review and retains its blockers and check categories

#### Scenario: Complete passing case
- **WHEN** current supported evidence and confirmed links satisfy the independently expected check inventory with every required check passing and no required blocker
- **THEN** the application accepts auto_cleared solely for reconciliation, with no payment authorization or execution

### Requirement: Recoverable guarded outcome promotion
Stored integrated results SHALL be promoted through recoverable bounded work. Promotion SHALL atomically recheck active request, case revision/version, shared context, selected immutable policy, current evidence authority and authoritative decisions. It SHALL commit accepted analysis, freshness, outcome, normalized checks/provenance and attributable history once. Valid obsolete results SHALL remain historical without changing current state.

#### Scenario: Result stored before promoter restart
- **WHEN** result storage succeeds and the process stops before promotion
- **THEN** restart resumes promotion without rerunning the workflow or duplicating accepted analysis, shared findings or history

#### Scenario: Correction, revocation or decision races promotion
- **WHEN** input/context, selected policy, evidence authority, active request or an authoritative decision changes before promotion commits
- **THEN** output cannot replace the current accepted analysis, clear stale state, close or reopen the case, and its obsolete disposition is retained

#### Scenario: Promotion response lost
- **WHEN** promotion commits and is repeated after a lost response
- **THEN** the same accepted result and outcome are returned without another case-version increment or history event

#### Scenario: Concurrent shared results
- **WHEN** separate requests carry a shared finding in the same snapshot and rule context
- **THEN** identical content is stored once and conflicting content is rejected without partial accepted state

#### Scenario: Failed unchanged rerun
- **WHEN** an unchanged rerun fails execution, mapping or promotion validation
- **THEN** its processing error remains visible while the previous accepted current result and outcome remain intact

### Requirement: Truthful accepted outcome inspection
Authorized existing batch/case reads SHALL distinguish completed execution, pending promotion, accepted current analysis, stale or historical output and processing failure. Accepted checks and grounded explanations SHALL resolve to retained source/correction provenance. Foreign readers SHALL receive no analysis metadata, raw envelopes, private paths or service credentials.

#### Scenario: Browser returns after completion
- **WHEN** an owner returns after closing the browser during processing
- **THEN** persisted execution and case reads show actual accepted auto-clearance or review-required outcomes, rather than a simulated completion or automatic payment approval

#### Scenario: Completed execution is not yet accepted
- **WHEN** the workflow completes but result validation or promotion has not succeeded
- **THEN** inspection identifies outcome-pending or failed import state without presenting an accepted reconciliation outcome

### Requirement: Frozen rejection authority
New application snapshots SHALL freeze a rejected registry member's persisted decision identity, actor, authority reference, recorded time and rationale under its organization/case authority. Existing snapshots SHALL remain immutable. Publication or mapping SHALL fail closed when a rejected member lacks attributable frozen authority; dispatch SHALL NOT substitute a later decision.

#### Scenario: Rejected demand in a fresh snapshot
- **WHEN** a fresh analysis snapshot contains a rejected invoice with a persisted rejection decision
- **THEN** it freezes that rejection authority so reconciliation excludes its demand while retaining it in duplicate detection

#### Scenario: Unattributable rejection
- **WHEN** a rejected registry member has no consistent rejection decision or a historical snapshot has only a rejection timestamp
- **THEN** fresh publication or legacy mapping fails explicitly without manufacturing authority, and retained snapshot bytes remain unchanged

### Requirement: Immutable PDF extraction configuration and transport
New PDF requests SHALL freeze extraction mode, model, parser/prompt/schema versions, evidence/preparation fingerprints and finite call/time/spend limits under server authority. Versioned transport SHALL carry bounded immutable authorized evidence without paths or secrets. Historical transports and snapshots SHALL remain unchanged; unsupported capability SHALL fail explicitly.

#### Scenario: Public configuration injection
- **WHEN** a browser attempts to set a model, credential, provider budget or extraction result in Start analysis
- **THEN** the command rejects these fields without dispatch and uses only approved server configuration

#### Scenario: Evidence revoked before hydration
- **WHEN** included PDF evidence loses current security or organization authority before dispatch
- **THEN** hydration fails safely without releasing its content to workflow execution

#### Scenario: Historical replay
- **WHEN** a historical CSV/EML request is retried after PDF support is enabled
- **THEN** its original transport, configuration, bytes and execution semantics remain unchanged

### Requirement: Shared immutable document extraction
A logical extraction SHALL be scoped to organization, document occurrence, byte/preparation identity and extraction configuration. Concurrent target jobs SHALL reuse one fenced durable record and completed output. Automatic recovery and ordinary case reruns SHALL NOT repeat completed extraction; uncertain dispatched calls SHALL retain reservations and SHALL NOT be silently redispatched.

#### Scenario: Several cases share the frozen batch
- **WHEN** concurrent target jobs need the same PDF extraction
- **THEN** one logical extraction owns provider dispatch and all jobs reuse its immutable validated record

#### Scenario: Crash after provider dispatch
- **WHEN** a process dies after dispatch but before recording a response
- **THEN** recovery exposes indeterminate extraction, retains the reserved cost and does not automatically spend again for that dispatch

### Requirement: Guarded PDF interpretation and outcome import
Import SHALL independently replay recorded extraction against frozen sources without provider calls, preserve original values separately from effective corrections and retain stable technical identities. Current-authority, request, revision and context guards SHALL fence publication. Current interpretation and accepted outcome SHALL become visible atomically and idempotently; failures SHALL NOT leave partial business updates.

#### Scenario: Correction races live completion
- **WHEN** an owner corrects a PDF field after its request was frozen and the old extraction result arrives
- **THEN** old output remains historical and cannot replace the correction or publish a current outcome

#### Scenario: Repeated result or failed import
- **WHEN** import is repeated or fails midway
- **THEN** it creates no duplicate revision/history effects and exposes no partially accepted interpretation or outcome

#### Scenario: Unknown fields remain unknown
- **WHEN** a valid recorded extraction lacks a required value or marks it uncertain
- **THEN** imported inspection preserves its blocker and no current auto-clear outcome is accepted

### Requirement: Owner-authorized transient extraction retry
An explicit owner rerun SHALL permit a new attempt generation after known transient extraction failure only within remaining batch/run allowances. Durable retries SHALL retain the original generation. Successful extraction SHALL be reused; permanent failures and indeterminate dispatched calls SHALL NOT be reopened by ordinary reruns. Prior failures and reservations SHALL remain immutable.

#### Scenario: Provider recovers after exhausted transient attempts
- **WHEN** an owner explicitly reruns a case whose PDF extraction previously failed transiently and authorized budget remains
- **THEN** one new bounded attempt generation is shared by the new submission's target jobs without resetting aggregate reservations

#### Scenario: Uncertain dispatched call
- **WHEN** an ordinary owner rerun encounters a PDF extraction with an indeterminate dispatched call
- **THEN** it reports that explicit recovery is required and sends no new provider call

### Requirement: Versioned scoped stage inspection
Authorized readers SHALL obtain versioned progress pinned to organization, batch, submission and request/run identities. Inspection SHALL expose bounded stage counts, safe reasons, observation revision and timestamps without raw evidence, provider responses or private paths. Existing execution inspection SHALL remain compatible.

#### Scenario: Recover and inspect a submission
- **WHEN** a reader returns after browser or service restart
- **THEN** persisted identities recover the same submission's progress and distinguish it from later case reruns

#### Scenario: Foreign or revoked reader
- **WHEN** a foreign reader or reader whose membership was revoked requests progress or discovery
- **THEN** current authorization denies access without disclosing batch or run metadata

### Requirement: Fenced ordered stage observations
Stage observations SHALL derive from actual lifecycle events, carry attempt generation and ordering, and persist under current lease authority. Repeated or older observations SHALL NOT double-count work or overwrite newer state. Progress SHALL remain observational and SHALL NOT alter immutable analysis inputs, result acceptance or business authority.

#### Scenario: Old executor resumes
- **WHEN** an expired worker publishes a stage after a replacement attempt owns the job
- **THEN** its write is rejected and the replacement progress remains authoritative

#### Scenario: Duplicate or out-of-order projection
- **WHEN** sync receives a repeated or older observation
- **THEN** stored progress does not regress or accumulate duplicate completed units

### Requirement: Honest lifecycle stage mapping
Progress SHALL represent validation/readiness, extraction, matching, reconciliation and outcome preparation from actual intake, execution and import events. Work completed before analysis SHALL remain distinguishable from current activity. Unobserved or unsupported stages SHALL remain explicitly unavailable; execution completion SHALL NOT imply accepted outcomes or payment authority.

#### Scenario: Intake already prepared
- **WHEN** analysis starts using finalized prepared evidence
- **THEN** progress reports prior validation/readiness accurately without pretending that validation restarted

#### Scenario: Completed workflow awaiting import
- **WHEN** workflow execution completes but application result disposition is pending
- **THEN** outcome preparation remains unfinished and no accepted-result total is fabricated

#### Scenario: Historical or invalid result
- **WHEN** import records a historical or invalid disposition
- **THEN** progress distinguishes that disposition from a current accepted result and retains failure or supersession information

### Requirement: Explicit progress cohorts and concurrency
Every count SHALL identify its unit and cohort. Unique files SHALL be counted by scoped occurrence identity, separately from case/request executions and repeated frozen-registry work. Concurrent stages SHALL remain visible. Unknown denominators SHALL remain unavailable; excluded or failed files SHALL NOT be counted as successful. No percentage or ETA SHALL be invented.

#### Scenario: Shared registry evaluated repeatedly
- **WHEN** multiple case requests each process the same frozen registry
- **THEN** request work is counted separately and unique file totals do not multiply by request count

#### Scenario: Concurrent stages with failures
- **WHEN** files or requests occupy extraction and matching while another fails
- **THEN** inspection retains both active-stage counts and the failed cohort without claiming all files passed

### Requirement: Progress freshness and recovery
Inspection SHALL distinguish queued, running, completed, partial-failure and failed processing from stalled or unavailable observation. Last actual progress SHALL be distinct from last successful observation. Polling SHALL be bounded, recover after disconnect and preserve last-known state with explicit freshness; heartbeat alone SHALL NOT prove stage advancement.

#### Scenario: Heartbeat without advancement
- **WHEN** a worker remains alive but no new work progress occurs beyond the declared freshness threshold
- **THEN** inspection reports stalled progress without inventing advancement or terminal failure

#### Scenario: Observation outage and recovery
- **WHEN** status becomes unavailable and later reconnects
- **THEN** last-known progress is labeled stale or unavailable and recovery resumes the same durable run without resubmission

#### Scenario: Legacy job lacks stage telemetry
- **WHEN** an existing job supplies only broad execution state
- **THEN** accurate execution totals remain available while unsupported stage detail is explicitly unavailable

### Requirement: Submission-scoped accepted-run outcome summary
Authorized readers SHALL obtain a bounded versioned summary of accepted result categories pinned to organization, batch and submission. Categories SHALL derive from persisted application acceptance, identify their run basis and observation time, and distinguish unavailable coverage from zero. Current batch or human-review totals SHALL not substitute for accepted-run results. Never-accepted historical or invalid results SHALL not establish clearance.

#### Scenario: Two submissions share a batch
- **WHEN** an authorized reader requests the outcome summary for one submission
- **THEN** only its accepted results contribute, and a later submission's results or current queue totals do not replace its recorded run categories

#### Scenario: Accepted review outcome
- **WHEN** an accepted result requires review rather than auto-clearance
- **THEN** it contributes to the review-required accepted-run category and remains successful processing without payment authority

#### Scenario: Historical or unsupported result
- **WHEN** a submission includes never-accepted historical or invalid results, or accepted results lacking provable category coverage
- **THEN** those dispositions or coverage gaps remain explicit and no accepted clearance category is inferred

#### Scenario: Foreign reader or summary outage
- **WHEN** a foreign or revoked reader requests the summary, or its backing read fails
- **THEN** authorization denies metadata disclosure or availability fails explicitly without fabricating an empty successful summary

#### Scenario: Human-resolved acceptance
- **WHEN** the immutable acceptance record reports human_resolved
- **THEN** the summary reports Human-resolved separately from Auto-cleared and Review required, without treating human resolution as deterministic clearance

#### Scenario: Accepted run is subsequently superseded
- **WHEN** an accepted request later becomes non-active because of another run
- **THEN** its original recorded acceptance category remains in its submission summary and superseded status remains a separate current-state attribute

### Requirement: Blocked stage participants remain distinguishable
Stage inspection SHALL distinguish participants blocked by an earlier failure from participants queued to run. Mixed stages SHALL retain active, queued, completed, failed and blocked counts with explicit cohort accounting. Earlier-stage completion SHALL not be erased by a later failure. Released progress consumers SHALL remain compatible through a separately versioned blocked-aware read.

#### Scenario: Extraction failure blocks matching
- **WHEN** an extraction failure prevents a request from reaching matching
- **THEN** matching reports that participant blocked rather than queued and does not imply it will start automatically

#### Scenario: Mixed blocked and active participants
- **WHEN** one request is blocked while another is running and a third remains legitimately queued
- **THEN** all three states remain separately counted without double-counting or marking the whole stage blocked

### Requirement: Independent execution and stage observation availability
Progress inspection SHALL preserve readable recorded execution totals when detailed stage observations are unavailable. Execution read availability, worker-stage availability and time of actual advancement SHALL remain distinguishable. Successful inspection SHALL not imply fresh worker advancement. Existing versioned progress and execution consumers SHALL remain compatible; observation fixes SHALL retain fencing and revision-order guarantees.

#### Scenario: Running request has no stage payload
- **WHEN** execution totals can be read but a running request lacks detailed telemetry
- **THEN** readable recorded execution totals remain available with explicit stage-detail unavailability and no invented stage advancement

#### Scenario: Database observation succeeds while worker updates fail
- **WHEN** the application reads retained request states successfully but workflow sync is unavailable
- **THEN** inspection distinguishes those recorded totals from live worker observation and preserves last actual advancement separately

#### Scenario: Reordered telemetry and restored observation
- **WHEN** a stale stage frame arrives after a newer one or observation resumes after an outage
- **THEN** stale data cannot regress the run, and recovery observes the same submission without restarting execution

### Requirement: Bounded selected-submission request activity
Authorized request activity SHALL remain pinned to the selected submission and use bounded pagination with safe request/run identity, observed stage state and available reasons. Missing observations SHALL be explicit. Activity inspection SHALL not require loading all result or evidence content and SHALL not create processing commands or infer a chronological event history from aggregate snapshots.

#### Scenario: Reader expands activity on a large batch
- **WHEN** a reader expands activity or requests the next page for a thousand-request submission
- **THEN** a bounded page is returned without fetching all request observations or evidence content

#### Scenario: Submission or organization changes during a read
- **WHEN** scope changes while an earlier activity request is in flight
- **THEN** the old response cannot populate the newly selected scope and foreign request metadata remains unavailable
