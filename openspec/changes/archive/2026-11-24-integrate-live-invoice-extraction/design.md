# Design

## Context

See [proposal](proposal.md) for motivation and story scope. The user confirmed the single Start analysis lifecycle during November 22 exploration and asked to retain a future large-batch path.

Observed integration points:

- `backend/src/normalization_parser.py` explicitly defers PDF; normalization is recoverable and fenced. Finalization is security-based and independent of interpretation (`backend/INTAKE.md`); it must remain so.
- `backend/ANALYSIS.md` and `analysis-persistence` currently require completed interpretation before publishing cases. This change deliberately extends that requirement for prepared PDFs; it does not silently reinterpret existing CSV requests.
- `backend/src/sync_mapping.py` hydrates CSV/EML text only. `agentic-workflow/src/workflows/application_mapping.py` requires CSV invoice source records and maps the complete registry.
- 046 already supplies `extraction_pdf.py`, `extraction_parser.py`, `ExtractionRunner`, exact citations and value/correction validation. Its parser is P1/P2 only, one unrotated image-free page and one to five technical lines. It is not a general document extractor.
- 071's `matching_broker.py` and workflow ledgers demonstrate a supervisor-owned provider boundary, conservative durable reservations and local replay. Reuse the boundary pattern, not its matching tool protocol or credentials in graph children.
- `tasks/xSyncrAI-070.md` records inherited OpenAI metadata/usage defects. The current extraction provider still constructs records in `finally` from unvalidated usage/model/status fields; integrated activation requires fixing this.
- Existing mock references are New batch/Batches, Evidence library, processing state, case evidence/citations and Harbor extraction correction. Mock processing timers are simulation only. Full decision controls and 074's carousel remain separate stories.

## Goals / Non-Goals

**Goals:** One explicit owner command queues paid extraction outside HTTP lifetimes; frozen evidence and model output remain replayable; original extraction and corrections have distinct authority; all target cases share complete reconciliation context.

**Non-Goals:** Distributed large-batch scheduling, increased current caps, generic PDF layout recognition, a second extraction provider, live matching in the new PDF variant, new review decisions, or changes to standalone command authorization. Existing 071 CSV live matching remains supported by its original variant.

## Decisions

### 1. Credential-free preparation before semantic extraction

Extend the application normalization consumer with a distinct PDF preparation result, not `normalization succeeded` or `extraction succeeded`. Invoke the same 046 parser implementation through a credential-free Linux subprocess with existing process/resource protections. Package that narrow parser for the application image through an explicit shared build input; do not copy/fork its layout algorithm or make backend depend on the workflow service process.

The prepared record contains byte/security identity, parser version, exact regions/page boxes, field paths, technical line ordinals and canonical preparation fingerprint. Write it atomically under the normalizer's claim and security/reset fences. No AI, source-derived business value validity, case publication or clearance occurs here. Unsupported layout is terminal and visible; transient infrastructure failure remains recoverable. The bounded parser may be rerun independently by workflow and application verification; fingerprints must match.

Preparation can finish before or after owner finalization. Finalization continues to freeze only eligible security-validated membership. Start readiness additionally requires completed supported preparation and approved live capability/configuration. Unsupported or unfinished included evidence blocks the whole start; do not quietly drop it or widen exclusion rules.

Alternative: paid extraction during automatic normalization would introduce spend before owner Start. Alternative: a separate Extract button adds another owner operation. Both conflict with the agreed flow.

### 2. Stable pending identities and immutable interpretation

Start atomically publishes one pending case per PDF document occurrence and one line per prepared technical ordinal alongside the existing receipt, frozen context and deliveries. Generate/reuse technical source identities from organization/document occurrence plus parser anchor version; never use invoice number, printed line number, filename or content hash alone. Two equal uploads remain distinct. Repeated printed line numbers remain separate technical lines.

Initial PDF business fields are explicitly unknown. Preserve the initial input revision and immutable preparation snapshot. Store model extraction as an immutable interpretation artifact referenced by the accepted analysis, not as an owner edit or an in-place rewrite of the original revision. Read models derive effective values from the accepted interpretation overlaid with current authorized correction operations. Applying a first interpretation does not increment input revision or batch context; owner corrections retain their existing revision semantics.

Extend correction validation to allow a pending PDF's structurally known field/line targets while retaining expected-version checks. A correction changes the effective revision/context and fences old current-result acceptance. Original extraction remains reusable as evidence, then effective corrections are applied separately for the new frozen request. No correction is falsely cited as printed PDF text.

### 3. New PDF transport and bounded server configuration

Introduce `durable-business-v4`, `application-source-v4` and `business-pipeline-v3` as explicit new variants, with separately versioned extraction artifacts and capability advertisements. Names are proposed additions, not edits to v1/v2/v3. Publish paired API/workflow contract candidates and executable historical fixtures. Maintain standalone `extraction-v1` compatibility; use a wrapper for durable record identity, configuration and accounting.

The server freezes extraction mode/model, prompt/parser/schema versions, authorized-run UUID, token/call/time limits, batch/run spend ceilings and price ceilings. Browser commands cannot supply these. CSV-only requests keep their existing variants; PDF requests use deterministic matching/reconciliation and may include supported CSV invoices/references and EML evidence. Do not silently enable 071 matching assistance in this variant.

Hydration rechecks current organization/security authority and verified byte hashes. Encode PDF bytes in a closed bounded binary representation (base64 with decoded/encoded size checks); retain CSV/EML source rows and prepared PDF fingerprints. No private path or evaluation label crosses the transport. The workflow needs no original-storage mount.

Keep existing 16 MiB encoded input, 10 MB aggregate source, 16-document, 100-case and 1,000-expanded-line limits or stricter applicable caps. Initial PDF live configuration admits at most three PDF documents per frozen context, at most two calls per document (one transient retry), six new provider dispatches per execution and a single 180-second execution deadline including replay. Use lower configured caps where necessary; readiness preflights all applicable bounds. Do not inherit the expanded 071 24-call ceiling. Exact model/token/spend values are required configuration, with no unapproved paid defaults. Large batches beyond these limits fail explicitly; this story does not claim increased scale.

### 4. Share extraction before complete-context reconciliation

Add workflow-owned extraction records and call/reservation ledgers with organization-scoped uniqueness over document occurrence, content/preparation fingerprints and provider/model/prompt/schema configuration. The key excludes target job, case request and effective corrections so unchanged ordinary reruns reuse original extraction. Any genuinely changed model/source/preparation configuration creates a separate logical extraction only through an explicit new owner run and approved budget.

Every target builds the same complete registry. Resolve PDF extraction records in canonical document order before checks that require the batch extraction set. Concurrent jobs use short fenced claims and bounded waits, never hold a DB transaction across provider I/O, and reuse successful terminal records. Avoid holding several document claims while waiting on another. A waiting job may retry only under existing bounded infrastructure rules; it cannot redispatch an owned/indeterminate call or reset spending limits.

An explicit owner rerun may open a new attempt generation only after a known transient extraction failure and only within the remaining immutable batch/authorized-run limits. Bind the generation to the committed owner submission identity shared by its target requests; automatic durable retries reuse that generation and cannot reopen exhausted work. Preserve every previous failure and reservation. Successful extraction is reused across generations; indeterminate dispatched calls remain held for explicit recovery and cannot be retried by ordinary owner reruns. PDF check identities bind the complete immutable extraction-record set as well as snapshot/rule/key, independently of target request. Cached reruns retain identity; recovered extraction creates a new evidence scope without overwriting previous unknown checks. The two-call per-document limit applies within one explicit attempt generation, while aggregate batch/run limits never reset. This recovery rule was confirmed by the user during apply.

Persist a terminal failure for permanent input/provider failures; a successful response with absent/uncertain fields is a completed interpretation with blockers. If any member lacks trustworthy extraction, dependent shared checks cannot establish clearance from an incomplete registry. The initial implementation can fail affected processing conservatively; it must not silently omit that member. Receipts/duplicates/rejected-demand rules retain their existing complete-context semantics and stable shared finding identities.

Per-document records allow future bounded scheduling without re-extracting each PDF for every target. Scaling will still require a separate throughput/capacity design and cross-batch checks where applicable; this is not a promise that chunking alone solves scale.

### 5. Supervisor-only provider access and durable accounting

Adapt 046's adapter behind a supervisor broker interface: the graph requests extraction over a bounded protocol; the supervisor independently verifies the prepared input and frozen configuration, reserves cost/call allowance transactionally and invokes the SDK. Parser and graph children receive neither key nor DB capability. Preserve no SDK hidden retries, no tools/repair loops and the existing exact field/citation validators. Provider completion is accepted only under valid extraction/job fences.

Freeze prices and compute conservative maximum input/output reservation before dispatch; account across document, batch and authorized-run ceilings. Matching and extraction ledgers must not inadvertently grant independent access to the same authorized run's total allowance. Reservations survive durable retries, cancellation, timeout and lost responses. A dispatched call without a recorded trustworthy outcome becomes indeterminate and is not automatically sent again. A known safe transient response can use the one permitted retry with a new reservation if all limits/deadlines allow.

Harden the shared OpenAI extractor first: strict nonnegative integer usage (reject booleans), bounded allowlisted metadata/status classification, sanitized model identity, and failure recording that cannot mask the original failure. Missing/invalid usage remains unknown, consumes a conservative reservation and prevents accepting a malformed response as successful. Record only validated needed response fields; no raw provider prose in public metadata. Regression-test standalone callers as well as the broker.

### 6. Replay, guarded import and existing UI

Worker/supervisor replay reconstructs exact PDF regions from frozen bytes and verifies recorded proposal fields, all citations, blockers, metadata and corrections locally. Application acceptance independently validates its frozen PDF anchors, field support, exact decimal semantics, effective corrections and deterministic outcome; it must not trust a workflow flag or invoke the provider. Include record IDs/fingerprints and complete extraction-set identity in results. Prove that tampering with a value while keeping a real citation fails both validators.

In one guarded application transaction store immutable interpretation records and accepted-result references, checks/history and current effective projection. Check active request, current security, policy, case revision, context and rejection authority. Repeated equal imports are no-ops; conflicting bytes fail; late output remains historical without overwriting corrected/current state. Accepted extraction and outcome cannot become partially visible. Terminal processing errors leave pending unknown fields with truthful failure status.

Extend existing bounded case endpoints and `frontend/src/cases/` to show source-backed values, method/model/version attribution, unknown/pending values and safe failures, retaining historical/stale banners and independently guarded original-content links. Follow mock citation/evidence placement; do not add designer playback controls or full review decisions. Start analysis retains 038's exact-command retry and refresh recovery, including pending PDFs.

### 7. Verification and acceptance

Extend extraction unit/SDK mocks, durable/integration suites and the existing disposable `database.verify_business_pipeline` / browser workspace harnesses. Cover preparation recovery/security/hash checks; identity duplicates; missing fields; mixed CSV/PDF registry demand and duplicates; schema/version compatibility; forged citations; correction races; lease loss; concurrent budget reservation; interruption after dispatch; terminal record reuse; replays with provider disabled; idempotent import; scoped readers and metadata bounds. Exercise actual Linux parser limits and no credential leakage in child environments. Test migration upgrade and runtime-role denials in disposable PostgreSQL.

Offline browser acceptance uses controlled provider responses through the actual supervisor boundary, never labels supplied to runtime or a substitute business executor. Then perform a separately authorized small live synthetic browser upload -> finalize -> Start -> actual extraction -> persisted case inspection smoke, with supported and missing-field documents plus honestly recorded provider-unavailable behavior. A controlled offline outage is reported separately from observed live failure. If live authorization is unavailable, keep that acceptance task open and report the limitation; standalone 046 evidence is insufficient.

## Risks / Trade-offs

- Prepared fields can be mistaken for validated extraction -> distinct states/contracts; no case fields adopted before guarded acceptance.
- Sharing a parser across service images creates packaging drift -> explicit common build input, pinned parser identity and reproducibility/contract checks.
- Complete batch context repeats local verification -> cache immutable records, cap this slice and fail explicitly on capacity; no silent registry partition.
- Crash after dispatch sacrifices availability -> indeterminate state and retained reservation avoid duplicate spending.
- Current active case-workspace changes may overlap -> use additive shared read fields and reconcile against their source before apply; do not rewrite another story's plan or completion state.
- Conservative limits can reject otherwise valid batches -> expose the actual limiting capability before Start and keep capacity expansion separate.

## Migration Plan

1. Add application PDF preparation/interpretation storage and workflow extraction/call/allowance storage through new forward migrations with scoped grants, fences and uniqueness. Allocate next unused migration/release identifiers at apply time; never modify published migrations.
2. Deploy compatible contract readers, independent validators and parser build inputs before advertising PDF readiness. Upgrade selected environments explicitly; startup never migrates or provisions policy.
3. Leave live PDF mode disabled until approved server configuration and a capable heartbeat exist. Run disposable offline migrations, recovery, service and browser checks first.
4. Enable only the explicitly authorized synthetic live scope and retain exact environment, model, version, request and spending evidence. No existing 046/071 budget authorization transfers.
5. Disable new PDF starts to roll back activation; retain frozen requests, records, reservations and history. Existing pending PDF jobs remain supported or honestly unavailable, never downgraded to CSV/skeleton. Use forward repair for populated environments.

## Open Questions

- Which supported model, token caps and current price ceilings will be used for the live smoke? Resolve from official provider documentation before execution and record the selected allowlist profile.
- What total spend, total request and retry limits will be explicitly authorized for that smoke? These fill required configuration; they do not alter the lifecycle or offline implementation plan.
