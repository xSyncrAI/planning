# case-inspection Specification

## Purpose

Provide authorized, bounded inspection of persistent invoice cases and their evidence, accepted analysis and history for review queue and case workspace consumers.

## Requirements

### Requirement: Current organization read authority
Case reads SHALL require current owner, reviewer or viewer membership in the requested organization. Missing and foreign case identities SHALL be indistinguishable under authorized organization access. Responses SHALL exclude private storage paths, credentials and evaluation labels.

#### Scenario: Foreign case lookup
- **WHEN** a member requests a case belonging to another organization
- **THEN** the response is the same not-found response as an unknown case and exposes no case metadata

#### Scenario: Revoked membership
- **WHEN** membership is revoked before read authorization
- **THEN** case data is denied even if the session previously read the case

### Requirement: Filtered bounded case collection
The list API SHALL return bounded deterministic cursor pages supporting status, exception type, supplier and batch filters and invoice/supplier/PO text search. Filters SHALL compose with organization scope. Malformed, duplicate or unknown parameters and cursors bound to different filters or organizations SHALL be rejected.

#### Scenario: Combined filters
- **WHEN** a reader selects review-required cases of a specified type and supplier in one batch
- **THEN** only matching cases are returned in deterministic order with a continuation cursor when more matches exist

#### Scenario: Stable equal-time ordering
- **WHEN** cases share creation times and the reader follows a cursor
- **THEN** the identity tie-breaker prevents repeated rows and pages remain bounded

#### Scenario: No cases exist
- **WHEN** the organization has no cases or no cases match
- **THEN** the API returns an empty items array and no continuation cursor

### Requirement: Explicit business state and unknown values
Case projections SHALL preserve separate processing, freshness, current and last accepted outcomes under business-api-contracts. Input revision and concurrency version SHALL remain distinct. Amounts SHALL use exact decimal strings; missing supplier identity, unevaluated discrepancy and absent analysis SHALL remain explicit unknowns.

#### Scenario: Never analyzed
- **WHEN** a stored case has no accepted analysis
- **THEN** its outcome is pending and no successful checks, zero discrepancy or generated explanation is invented

#### Scenario: Changed evidence after clearance
- **WHEN** a previously cleared case has stale accepted analysis
- **THEN** its current outcome is null, its prior clearance remains historical and closure is prohibited

#### Scenario: Failed unchanged rerun
- **WHEN** an unchanged rerun fails after current accepted clearance
- **THEN** processing is failed while current freshness and clearance remain represented

### Requirement: Traceable case detail
Detail reads SHALL expose current invoice header and line values, classifications, pack identity, revisions, source references and accepted-analysis checks with their execution/result semantics. Historical or in-flight runs SHALL NOT masquerade as current accepted analysis. Collections within detail SHALL be bounded with independently traversable continuation links.

#### Scenario: Large case
- **WHEN** invoice lines, checks or evidence exceed the first detail page
- **THEN** continuation reads reconstruct each collection without silent truncation or unbounded responses

#### Scenario: Check could not execute
- **WHEN** an accepted check has processing_failed execution
- **THEN** its result remains null rather than being presented as a completed business discrepancy

### Requirement: Evidence access remains independently guarded
Case source links SHALL identify scoped documents, source records and locations and reuse authorized content/provenance access. A case link SHALL NOT confer content authority or bypass current security, integrity or provenance readiness checks.

#### Scenario: Evidence becomes unavailable
- **WHEN** a reader follows a case source link after its validation authority is fenced
- **THEN** original-content access fails safely under the evidence service policy while retained case identity remains inspectable

### Requirement: Ordered bounded case history
Case history SHALL expose attributable persisted case events in deterministic timestamp/identity order with bounded continuation. Intake history SHALL remain distinguishable from case events. Missing historical actor or analysis data SHALL remain unknown.

#### Scenario: Equal-time events
- **WHEN** multiple case events share a timestamp
- **THEN** pagination retains a stable identity order and preserves every event

### Requirement: Inspection has no business side effects
Case GETs SHALL NOT create cases, revisions, evidence links, analysis requests, decisions or case events. Normalization and finalization SHALL remain pre-case operations. Initial case/revision production SHALL be reserved for the explicit Start analysis lifecycle owned by story 038.

#### Scenario: Finalized invoice without a case
- **WHEN** a reader lists cases after invoice finalization but before Start analysis creates cases
- **THEN** no case is synthesized and no business rows are written

### Requirement: Versioned contracts and safe availability
Case endpoints SHALL publish additive versioned response/error contracts with bounded schemas and executable examples. Database or required capability unavailability SHALL return a safe unavailable response rather than an empty success or partial misleading detail. Existing database-free diagnostics SHALL remain usable.

#### Scenario: Database unavailable
- **WHEN** case persistence cannot be reached
- **THEN** the API returns service unavailable without database internals and does not claim that the organization has no cases

### Requirement: Honest PDF extraction inspection
Authorized existing case inspection SHALL distinguish queued/running extraction, completed interpretation with field blockers, processing failure and accepted reconciliation. Unknown PDF fields SHALL remain unknown until guarded acceptance. Bounded metadata SHALL identify actual provider/model/parser/prompt versions and available usage without credentials, paths or raw provider responses.

#### Scenario: Pending PDF case
- **WHEN** a reader opens a PDF case after Start analysis but before extraction acceptance
- **THEN** inspection shows stable case/line identity, pending processing and unknown business fields without invented amounts, supplier names or successful checks

#### Scenario: Missing field or provider outage
- **WHEN** extraction completes with a missing required field or fails due to provider unavailability
- **THEN** existing inspection shows the distinct blocker or processing failure with no false completion or clearance

### Requirement: PDF values retain exact provenance
Accepted PDF values SHALL expose exact original text, independently validated page/region references and scoped original-document links through existing inspection. Effective corrections SHALL remain distinguishable from original extraction. Extraction results SHALL NOT bypass current evidence authorization or replace newer case state.

#### Scenario: Inspect extracted invoice amount
- **WHEN** an authorized reader follows an accepted PDF amount citation
- **THEN** its text and page/location resolve to the immutable authorized source without falsely attributing corrected text to the PDF

#### Scenario: Revoked evidence access
- **WHEN** retained extraction is inspected after source access is revoked
- **THEN** case history remains safely inspectable under current case authority while original-content access is independently denied

### Requirement: Discoverable case revisions
Authorized readers SHALL discover every retained case input revision through bounded deterministic pages. Each entry SHALL identify its immutable revision, recording time, known actor, current-input marker and scoped detail links. Known original and correction values and evidence membership SHALL remain accessible; unprovable historical membership SHALL remain explicitly unknown.

#### Scenario: Discover a revision without a correction receipt
- **WHEN** a reader lists a case with an initial revision and two correction revisions
- **THEN** all three revisions are discoverable and their detail links identify the correct immutable header, stable lines and evidence membership

#### Scenario: Historical values after later correction
- **WHEN** the current PO reference differs from an earlier revision
- **THEN** the earlier detail retains its exact prior value and provenance while current case reads continue to expose the effective current value

#### Scenario: Unknown legacy membership
- **WHEN** a retained revision has no provable complete historical evidence membership
- **THEN** inspection labels membership unknown rather than substituting the current link set or presenting a verified empty set

### Requirement: Discoverable logical analysis runs
Authorized readers SHALL discover retained analysis requests for a case as distinct logical runs, including pending, failed, superseded and historical requests. Entries SHALL expose request/submission identities, pinned input revision, shared context and policy versions, safe processing/import state and separate active-request and accepted-result markers. Worker retries SHALL NOT become additional logical runs.

#### Scenario: Unchanged rerun and retry
- **WHEN** an owner submits an unchanged new-key rerun and its worker retries automatically
- **THEN** history has one new logical run with the retained input revision and a new request identity, while automatic retries retain that identity

#### Scenario: Old pending run is superseded
- **WHEN** a new authorized request supersedes an earlier pending request
- **THEN** both remain discoverable and only the new request is active, independently of which result remains accepted

#### Scenario: Failed rerun after clearance
- **WHEN** an unchanged rerun fails after an earlier accepted clearance
- **THEN** history reports its processing failure separately and the earlier current accepted outcome remains unchanged

### Requirement: Run-bound historical findings
Historical run reads SHALL bind values, checks, shared participants, explanations, citations and version metadata to the selected immutable request/result. They SHALL distinguish frozen inputs from effective values adopted by that run, including PDF interpretation and owner corrections. Missing, unsupported or invalid historical projections SHALL report availability explicitly without substituting current findings or fabricating completion.

#### Scenario: Earlier result inspected after new acceptance
- **WHEN** a reader opens an earlier run after corrected evidence produces a new accepted result
- **THEN** the earlier run exposes its own comparisons, explanation and provenance with historical labeling, without returning the newer result's content

#### Scenario: Pending or failed first run
- **WHEN** the selected request has no valid stored result
- **THEN** inspection exposes its actual execution state and explicit findings unavailability without successful checks, invented values or clearance

#### Scenario: PDF interpretation differs from input revision
- **WHEN** a run adopted PDF extraction while its immutable submitted revision had unknown business fields
- **THEN** inspection distinguishes the submitted unknowns, run-specific extracted values and owner corrections without reading a later interpretation as that run's input

#### Scenario: Shared finding inspection
- **WHEN** an earlier run contains a shared quantity finding
- **THEN** the finding retains its own frozen context and attributable participants without mixing later case revisions or counting shared exposure as independent losses

### Requirement: Inspectable decision applicability
History SHALL preserve immutable decision receipts and distinguish their committed effects, resolution applicability recorded at run acceptance, and applicability to the current accepted analysis. Changed or unprovable semantic evidence SHALL NOT inherit resolution authority. Legacy acceptance applicability without recorded proof SHALL remain unknown rather than being asserted as a historical fact.

#### Scenario: Unchanged semantic discrepancy
- **WHEN** a new accepted run has the same certain semantic evidence scope as a previously resolved issue
- **THEN** inspection identifies the applicable resolution and original receipt without implying that a new owner decision occurred

#### Scenario: Evidence or rule changes
- **WHEN** a new accepted run changes a resolved scope's compared values, source authority, participants or rule basis
- **THEN** the earlier decision remains inspectable and the affected current issue requires renewed review

#### Scenario: New decision after run acceptance
- **WHEN** an owner resolves an issue after a run was accepted
- **THEN** current applicability can reflect the new receipt while the recorded acceptance applicability for that run remains unchanged

#### Scenario: Legacy acceptance lacks proof
- **WHEN** an earlier accepted run predates durable applicability observations
- **THEN** inspection reports acceptance applicability as unknown and preserves any independently available decision receipt and semantic basis

### Requirement: Historical pagination and current authority
History endpoints SHALL use bounded deterministic pages and scope continuations/fragments to organization, case, collection and selected historical identity. Every read SHALL recheck current organization authority. Historical identifiers SHALL grant no source-content authority. Historical reads SHALL have no business writes or provider calls and SHALL exclude raw envelopes, private paths, credentials and evaluation labels.

#### Scenario: Cross-case or cross-run cursor
- **WHEN** a reader reuses a cursor or fragment identity for another organization, case, run or collection
- **THEN** it is rejected without disclosing foreign metadata or rebinding to the other resource

#### Scenario: Acceptance during pagination
- **WHEN** case acceptance advances while a reader traverses a selected historical run
- **THEN** continuation either retains that run's pinned content or reports an explicit version conflict, and never silently switches to the newer result

#### Scenario: Revocation after first page
- **WHEN** organization membership or source-content authority is revoked after a first history page
- **THEN** subsequent case reads reauthorize membership and source retrieval independently enforces current security and integrity gates

#### Scenario: Unavailable or oversized historical projection
- **WHEN** required history persistence is unavailable or a selected stored projection cannot be safely served within published limits
- **THEN** inspection returns safe unavailability rather than a misleading empty successful history or a partially truncated exact value

### Requirement: Existing correction and rerun lifecycle compatibility
History SHALL reflect existing owner corrections and explicit reruns without creating either during reads. Material field or eligible same-batch evidence-link changes SHALL retain new revisions and stale prior analysis until explicit rerun acceptance; no-ops SHALL retain revisions. Finalized batch membership SHALL remain closed and rejected cases SHALL remain closed to new corrections/reruns.

#### Scenario: Newly associated included receipt
- **WHEN** an owner materially links an eligible receipt already included in the finalized batch and explicitly reruns the case
- **THEN** history preserves old/new link membership, the new revision and request, prior decisions and any renewed-review requirement without changing original evidence

#### Scenario: Correction before rerun
- **WHEN** an owner saves a material correction without submitting a rerun
- **THEN** history exposes the new revision and stale accepted analysis but no new logical run or automatic clearance

#### Scenario: No-op and exact replay
- **WHEN** a correction is a semantic no-op or an authorized command is replayed exactly
- **THEN** discovery contains no duplicate revision, logical run or decision caused by that no-op or replay

#### Scenario: Later upload or rejected case
- **WHEN** a caller attempts a new upload into finalized membership or a new correction/rerun on a rejected case
- **THEN** the existing command refuses the operation and historical inspection does not reopen the batch or case

### Requirement: Combined review collection filter
The case collection SHALL accept cohort=review_required as the union of awaiting_review and awaiting_information under existing effective-state precedence. It SHALL compose with search, exception, supplier and batch filters. Cohort and status SHALL be mutually exclusive; unsupported, duplicate or conflicting filters SHALL return validation errors. Existing single-status and unfiltered reads SHALL remain compatible.

#### Scenario: Combined review pagination
- **WHEN** review-required results span several pages and include waiting cases
- **THEN** one deterministic server continuation traverses both statuses without merging independent status pages or including stale, rejected, cleared or processing-pending cases

#### Scenario: Filter-bound continuation
- **WHEN** a cohort cursor is reused with a different status, cohort, search, supplier, type, batch or organization
- **THEN** it is rejected rather than rebound to a different collection

#### Scenario: Conflicting selectors
- **WHEN** a request supplies both cohort and status or repeats cohort
- **THEN** it receives a documented validation error without applying an arbitrary selector

### Requirement: Exact filtered collection count
Case collection responses SHALL include total_count as an exact nonnegative integer string for all matches before cursor pagination. Count and rows SHALL use the same authorized database snapshot and effective predicates. Counting SHALL NOT fetch all rows into the browser or change bounded page behavior. Failed or timed-out counts SHALL return safe unavailability rather than partial or fabricated totals.

#### Scenario: Search on later page
- **WHEN** a reader requests a continuation under search, type and batch filters
- **THEN** total_count describes the whole matching collection, not the page length or only remaining rows

#### Scenario: Empty match
- **WHEN** no case matches the authorized predicates
- **THEN** total_count is "0", items is empty and no continuation is returned

#### Scenario: Concurrent state change
- **WHEN** a case changes while the collection read runs
- **THEN** count and returned rows reflect one snapshot; separate summary observations remain explicitly live and can differ

#### Scenario: Authority or dependency failure
- **WHEN** membership is revoked or required count persistence is unavailable
- **THEN** the read is denied or safely unavailable and does not disclose a foreign count or report an empty successful queue

### Requirement: Additive queue count contracts
Published case collection contracts SHALL document cohort selection, selector conflicts, exact total_count and cursor binding, with executable examples. Existing case status values and single-status consumers SHALL remain supported. Counts and filters SHALL introduce no business writes, provider calls or evaluation-label access.

#### Scenario: Existing consumer
- **WHEN** an existing single-status client reads the updated collection
- **THEN** its status meaning, order, bounded rows and continuation semantics remain unchanged alongside the additive count

### Requirement: Case-wide reported check cohort
Prioritized check reads SHALL report exact totals for distinct checks associated with the selected case and accepted analysis, including shared checks once per case. The applicable denominator SHALL exclude explicit not-applicable checks and include reported pending, failed and unsupported checks. It SHALL describe reported coverage, not assert that every possible rule ran. Missing cohort coverage SHALL remain unavailable.

#### Scenario: Mixed reported results
- **WHEN** a case reports three passes, one failed check with an applicable human resolution, two unresolved failures, one pending check and one not-applicable check
- **THEN** the summary reports three of seven applicable reported checks passed, one human-resolved and one separately excluded not-applicable check, independent of page size

#### Scenario: Empty or unavailable cohort
- **WHEN** no analysis exists, no checks were reported or a complete cohort cannot be established
- **THEN** the UI explains the specific absence or unavailable denominator and never claims all checks passed or substitutes seven sample checks

### Requirement: Globally prioritized bounded check reads
The application SHALL provide bounded prioritized check pages ordered across the entire reported cohort by review-needed, not evaluated, human-resolved and passed, with deterministic identity tie-breakers. Explicit not-applicable items SHALL follow these groups with separate labeling. Totals and rows SHALL share one authorized snapshot. Continuations SHALL bind organization, case, analysis, input revision and resolution observation.

#### Scenario: Attention beyond an old page boundary
- **WHEN** a failed check occurred after many passing checks in the recorded explanation order
- **THEN** it precedes passing checks in prioritized pages without requiring the browser to fetch the full collection

#### Scenario: Concurrent decision or acceptance
- **WHEN** a decision, correction or accepted analysis change invalidates a continuation's observation
- **THEN** the API returns a version conflict instead of mixing observations, and the UI offers refresh without retaining misleading current totals

### Requirement: Proven check-specific human resolution
Human-resolved presentation SHALL require server-proven current applicability of an explicit resolution to the individual completed failed business check. The recorded deterministic result SHALL remain visible and unchanged. Resolution SHALL NOT increase pass counts. Unknown, changed or unprovable applicability SHALL NOT establish resolution; rejection, request-information and case-level status SHALL NOT imply check resolution.

#### Scenario: Partially resolved case
- **WHEN** a decision resolves one of two business discrepancies
- **THEN** only the covered check receives a human-resolved badge and receipt link, the other remains review-needed and deterministic pass totals are unchanged

#### Scenario: Changed basis or stale analysis
- **WHEN** evidence changes or analysis becomes stale
- **THEN** prior resolution remains inspectable in history but cannot supply current human-resolution authority to the changed or historical check projection

### Requirement: Honest execution and result presentation
Only completed deterministic pass results SHALL count as passed. Pending, not-run, processing-failed, unable-to-evaluate, unsupported and unknown states SHALL retain explanatory not-evaluated presentation. Not-applicable results SHALL be explicitly labeled and excluded from the applicable denominator. Check presentation SHALL NOT infer outcomes from prose, mock issue types or case status.

#### Scenario: Pending or failed execution
- **WHEN** a reported check has no completed business result
- **THEN** its card identifies the actual execution limitation and does not display a pass or completed discrepancy

#### Scenario: Missing explanation
- **WHEN** a reported check has structured values but no explanation
- **THEN** the check remains in the cohort with explicit explanation unavailability and no fabricated narrative or citations

### Requirement: Accessible reusable outcome cards
The case workspace SHALL present compact cards with text badges and distinct icons and semantic accents for review-needed, not evaluated, human-resolved and passed. It SHALL preserve exact comparisons, readable explanations, scoped provenance/source access, existing history links and stale-analysis indications. Controls SHALL support keyboard and screen-reader use, visible focus, adequate contrast, long content and narrow layouts without relying on color alone.

#### Scenario: Long comparison at narrow width
- **WHEN** a reader inspects long exact values and explanation text on a narrow screen
- **THEN** content remains readable, overflow is contained and technical/source controls remain keyboard accessible

#### Scenario: Historical accepted result
- **WHEN** accepted findings are stale
- **THEN** the cards and totals are labeled historical and cannot imply current clearance or payment authority

### Requirement: Additive outcome inspection compatibility
Prioritized reads SHALL publish versioned contracts and retain existing checks, explanation and history consumers. Every page SHALL reauthorize current membership and expose only scoped safe data. Dependency failure SHALL return explicit unavailability. Reading SHALL create no decisions, corrections, runs, business outcomes or provider calls. Reconciliation clearance SHALL remain distinct from payment authority.

#### Scenario: Access revoked or service unavailable
- **WHEN** access is revoked or a required projection dependency fails
- **THEN** the UI clears invalid scoped results or displays explicit unavailability without fabricated zero totals or successful empty results

#### Scenario: Existing review controls
- **WHEN** the new presentation is integrated into the case workspace
- **THEN** existing correction, rerun, decision and history flows retain their established ownership and behavior without duplicate actions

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
