# xSyncrAI bounded workflow design

## Context

This is the maintained design deliverable for [xSyncrAI-043](../../tasks/xSyncrAI-043.md). It defines planned business analysis; it does not establish runtime conformance. See the [architecture](SyncrAI-MVP1-Architecture.md#5-langgraph-workflow), [fixture contract](../product/xSyncrAI-Fixture-Contract-v0.1.md), and [HTTP foundation](../../backend/src/contracts/foundation.py) for owning boundaries. The delivered `agentic-workflow/src/workflows/demo.py` uses a TypedDict state, a compiled graph and separately validated request/result models. It provides only `normalize_message` and `build_result`; its synchronous HTTP endpoint and one-shot CLI are diagnostics. The separate [044 business skeleton](../../tasks/xSyncrAI-044.md) now executes the credential-free sample and budget/failure paths. It does not replace this diagnostic or establish production extraction, matching, reconciliation, real-provider or durable-job conformance.

`backend/src/contracts/foundation.py` already defines closed `AnalysisMetadata`, `EvidenceReference`, and `CheckObservation` components; the workflow consumer currently pins release 7.2.0. Those components are foundations rather than a complete request/result envelope. The fixture contract explicitly leaves check scope, compared values and derived provenance to 043/048. Maintained analysis-persistence requirements own immutable context, shared check participation and lease fencing.

## Goals / Non-Goals

**Goals:** Give downstream developers an explicit node interface and failure matrix; publish a maintained design during 043 apply; verify acceptance through contract walkthroughs and source traceability.

**Non-Goals:** No runtime code, new dependencies, published HTTP release, queue implementation, provider selection, schema migration, frontend changes or business rule implementation in 043. No node checkpoint recovery or graph suspension for review. Application-owned current outcome, corrections and reviewer actions remain outside graph state mutation.

## Decisions

### 1. Separate immutable input, stage state and result

Use validated closed boundary models when 044 implements the graph; TypedDict may describe internal state but is insufficient boundary validation. Each node returns only its owned output section. Keep the original input unchanged and prohibit nodes from changing request identity, revisions or frozen context. Prefer a simple sequential graph to reducers and concurrent state merging for this small POC.

| State section | Contract and owner |
| --- | --- |
| `input` | AnalysisMetadata; frozen invoice fields/source record references; authorized evidence manifest; persisted corrections with provenance; frozen supplier/PO/receipt records, invoice registry including rejection state, candidate links and confirmation state. Producer 038; receiver 044/045. |
| `evidence` | Manifest-resolved source identity, content hash, validated source profile, parser/normalization version and bounded source content. No arbitrary model-selected URLs or filesystem paths. |
| `fields` | Field path including line identity, raw text, validated typed value or null, validation findings, method, source references and correction origin. Exact decimal strings at boundaries; Decimal for calculations, never binary float. |
| `links` | Relation type, source/target application IDs, exact/reviewer/AI method, confirmed flag, evidence and candidate completeness/uncertainty. AI output cannot set confirmation. |
| `checks` | CheckObservation plus check type, scope, participant case/line IDs, compared decimal values, tolerance, applicability basis, source/derived references and rule version. Shared checks identified by context + PO line + check type. |
| `analysis` | Review blockers, unresolved issues and clearance prerequisites satisfied flag. This is a recommendation, never a persisted case outcome. |
| `explanation` | Grounded summary and claim-to-reference/check IDs, open questions, model or deterministic method, warnings. |
| `execution` | Execution attempt ID, stage, deadline, provider attempt ledger, actual model/prompt/parser versions, timings and sanitized failure information. Separate from immutable logical request. |
| `result` | Correlated metadata, fields, links, checks, advisory analysis, explanation, warnings and lineage; emitted only after final validation. |

Lists preserve stable source/line identities; references must resolve within the frozen authorized context. Collection/content size limits come from intake/fixture contracts; downstream request schema work must make transport bounds explicit rather than silently truncating evidence. 043 publishes this logical contract, not a new wire format or release. 044 owns executable stub models; 038/039 and 045 own transport/import compatibility and publication when required.

### 2. Finite node sequence with explicit terminal failure edges

```text
START --> validate_request --> resolve_evidence --> extract_fields
       --> validate_and_correct --> match_records --> run_checks
       --> build_analysis --> explain_or_fallback --> validate_result --> END

Any unrecoverable processing error --> terminal_failure
Missing fields / unresolved links --> continue with review blockers --> END
```

| Node | Input → owned output | Responsibility and failure behavior |
| --- | --- | --- |
| Validate request | Raw request → immutable `input` | Deterministic schema/version/identity validation; reject invalid input before graph execution. |
| Resolve evidence | Authorized manifest → `evidence` | Deterministic, run-scoped retrieval; verify identity/hash/profile. Authorization and corrupt/unsupported source errors terminate processing; transient retrieval errors are job-retry candidates. Existing owner-session evidence routes do not imply the future run-scoped endpoint exists. |
| Extract fields | Evidence + normalized source records → provisional `fields` | Structured records reuse deterministic normalization. PDF interpretation can use one provider operation. Retain source text; never infer an absent required value. Malformed extraction response is a permanent extraction processing failure; uncertain/missing values in a valid response continue to review. |
| Validate and correct | Provisional fields + recorded corrections → validated `fields` | Deterministic fixture type/scale/capacity/arithmetic checks, preserve raw invalid values; apply only authorized persisted corrections with original and correction lineage. |
| Match records | Validated fields + frozen context → `links` | Exact IDs first; one optional bounded AI suggestion operation. Exhausted transient provider failures or invalid suggestions leave unresolved candidates, with warnings. No narrowed candidate set solely from AI confidence. |
| Run checks | Fields + links + registry/receipts → `checks` | Deterministic versioned fixture catalogue, zero tolerance and per-line ROUND_HALF_UP under supported scales. Run independent checks even when others are blocked. No allocation or reservation of receipts. |
| Build analysis | Fields + links + checks → `analysis` | Deterministic review blockers and eligibility recommendation. No model can override missing requirements, unsupported inputs or failed checks. |
| Explain or fallback | Supplied evidence + computed checks → `explanation` | One optional provider operation; reject unsupported claims/references and use a check-based summary for any explanation failure. |
| Validate result | All sections → `result` | Validate schema, request/revision correlation, source membership, derived lineage, check consistency and explanation support. Failure emits no completed result. Durable result persistence is outside the graph. |

A normal result with review blockers is processing success. There is no human interrupt node; a correction creates a new immutable request. An unchanged rerun creates a new request identity without changing input/context revisions. A retry of that request preserves its identity.

### 3. Restricted, replaceable provider adapter

Expose three typed operations: extract, suggest matches, explain. Supply only necessary evidence for each operation and validate output before merging it. Treat source instructions as data. No model tool registry, approval/payment tools, application SQL access, evaluation-label access, or unrestricted retrieval. Never use labels to create stub outcomes: recovery stubs contain only declared stage inputs/responses.

Stub operation uses the same response contracts and budget instrumentation; 044 must work without credentials. Provider/model choice is deferred to 046/049. Prompt/model versions record actual calls; deterministic-only execution uses null model/prompt metadata, with per-stage attempt metadata accommodating multiple real models later. Do not invent a provider version when fallback runs.

### 4. Approved execution budgets and retry ownership

Confirmed by the user November 15, 2026: 30-second maximum provider attempt, one transient retry per operation, six total provider attempts per execution, 180-second execution deadline, no model repair loop, and three durable executions maximum (initial plus two retries). Each execution offers at most one extraction, matching and explanation operation; batching source content is within an operation, not permission for additional calls. Larger documents that exceed supported limits must produce explicit limitations rather than an unbounded per-page loop.

Use one budget owner at the runner/adapter boundary. Count before dispatch, including timeouts and unsuccessful calls. Disable SDK retries. The retry waits one second plus bounded jitter; a provider Retry-After replaces the shorter wait only when it fits the remaining deadline. For a concrete downstream default, jitter is 0–250 ms. Every call timeout is min(30 seconds, remaining execution time); backoff and evidence access consume the same monotonic deadline. Downstream implementation must use cancellable calls or an isolatable execution boundary so timeouts do not leave uncontrolled work running. On exhaustion no new operation starts; explanation uses fallback if time permits, matching remains unresolved, required extraction fails processing.

No node-level restart/checkpoint promise. In 045, retry the graph from immutable input only after a transient processing failure, with default job delays of 5 then 15 seconds. These delay/jitter values are proposed implementation defaults, distinct from the approved numerical caps. Persist attempt metadata; fence all writes using the current lease. Do not retry permanent schema/reference/authorization errors, successful review results or successful explanation fallback. The total logical-request provider cap is 18. A future manual retry must be a separately visible new logical request, not silently reset the exhausted counter. Deadline exhaustion is terminal for that logical request by default, avoiding repeated predictable overruns.

### 5. Provenance and policy preservation

Reuse EvidenceReference semantics: UUID occurrence/document/source record identity, exact source text, CSV header as record 1, PDF page and optional boxes, and canonical EML code-point spans. Derived values are a separate logical reference carrying snapshot/context identity, rule version and contributing source or derived IDs; do not pretend a computed value has a direct CSV/PDF location. Require an acyclic, resolvable lineage graph.

Shared PO-line comparisons preserve confirmed, potential and unbounded demand and candidate completeness. Two 40-unit invoices against 50 received units reference a single shared 30-unit shortfall. Duplicate detection retains rejected invoices in detection history while demand follows the frozen rejection state. Neither reviewer resolution nor analysis reserves quantities or pays an invoice.

`CheckObservation` vocabulary is authoritative: completed checks have pass/fail/unable_to_evaluate/not_applicable; incomplete checks have null result. Input/unsupported issues are distinct from business exceptions. The application alone verifies freshness, rejection precedence, active request and required checks at import; graph eligibility never closes a case directly.

### 6. Design acceptance and downstream verification

The table below assigns runtime verification to downstream stories. The design walkthroughs following it were inspected during 043 delivery; they are documentation evidence, not executed business-graph tests:

| Scenario | 043 design review evidence | Runtime owner |
| --- | --- | --- |
| Valid credential-free sample | Trace identities and each node's inputs/outputs | 044 |
| Missing PO / uncertain invoice date | Review blockers; independent arithmetic retained | 046/047/048 |
| Exact versus AI candidate | Only exact/authorized confirmation establishes links | 047 |
| Two 40-unit invoices / 50 receipts | One shared check and derived source lineage | 048 |
| Schema failure / unsupported source / denied evidence | Permanent failures, no model repair or automatic job retry | 044/046/045 |
| Provider transient retry and SDK retry disabled | Calls 1–6, no seventh; timeouts and waits counted | 044 stubs; 046/049 real adapters |
| Deadline and explanation outage | No completion past deadline; fallback while time remains | 044/049 |
| Three durable failures / lost lease | No fourth execution or stale write; at most 18 calls | 045 |
| Correction or rejection before late import | Correlation, freshness and rejection remain authoritative | 039/050 |
| Malicious document instruction / labels | Restricted adapter, no authority or evaluation leakage | 046/049 |

## Risks / Trade-offs

- Six calls/180 seconds constrain large documents → support small bounded MVP inputs, expose limits and tune only through an explicit policy revision.
- Retries can repeat billable calls after crashes → persisted attempts and the aggregate 18-call ceiling; no exactly-once claim or currency cost guarantee. Token/cost settings need provider-specific validation later.
- Design-only specs can be mistaken for delivered runtime → task evidence and documentation explicitly separate 043 acceptance from downstream conformance.
- Existing components lack complete business envelopes → define logical extensions here and use release tooling in owning implementation stories; never mutate immutable releases.

## Migration Plan

No runtime rollout or database migration. This document is linked from the architecture and workflow README; 043 delivery evidence is recorded in its task file. Rollback consists of reverting those documentation edits; the diagnostic remains unchanged. Sync/archive occur only when separately requested.

## Open Questions

Provider/model and provider-specific token limits remain deferred to real adapter stories 046/049; credential-free contract validation does not depend on that selection. No unresolved product decision blocks the design spike.


## Credential-free sample walkthrough

This is a paper trace, not an invocation of the existing diagnostic or a future business endpoint. Use opaque application UUIDs for request R, organization O, batch B, case C, occurrence I and document D; aliases here are only readable notation. Set input revision and batch context version to `1`, keep expected case version separate, and record schema/pack/rule/graph versions. Frozen synthetic invoice INV-043 has a confirmed supplier and PO, one line with quantity `2`, unit `EA`, unit price `10.0000`, line amount `20.00`, tax/shipping/discount `0.00`, and total `20.00`; all required date/identity fields are supplied. The frozen context contains the matching PO line, two eligible received units, and no duplicate invoice. No expected outcomes or labels enter runtime input.

| Stage | Trace inspected for design conformance |
| --- | --- |
| Validate request | Preserve R/O/B/C and all version fields; reject unknown/unsupported request data before execution. |
| Resolve evidence | Use a declared in-memory stub manifest of already validated normalized CSV records. Resolve I/D/source UUIDs and hash; no HTTP endpoint, credentials or database is assumed. |
| Extract fields | Copy source values deterministically with CSV record 2 and the relevant column plus exact parsed text. Provider calls remain zero. |
| Validate and correct | Preserve raw values and typed decimals separately. No corrections in this sample; if supplied, retain authorized correction identity and original field lineage. |
| Match records | Exact supplier, PO and PO-line identifiers resolve to unique frozen records; receipt and registry context remain unchanged. |
| Run checks | Structure, required-field, identity, compatibility, arithmetic, price, quantity and duplicate checks use fixture prerequisites. Arithmetic gives 2 × 10.0000 = 20.00; coverage compares demand 2 with received 2 without reserving units. |
| Build analysis | With every required check passing and no unresolved input/link issue, report eligibility as an advisory flag; never write `auto_cleared` into application state. |
| Explain or fallback | A deterministic stub summary cites the computed checks and source references. Actual model/prompt versions are null. |
| Validate result | Check correlation, source membership, execution/result consistency and derived lineage; emit a schema-valid result only within the deadline. Persistence/import remain downstream. |

Variant: remove the PO link and invoice date. Validation records missing required fields; PO-dependent checks complete as `unable_to_evaluate`, arithmetic still passes, and analysis contains review blockers with false eligibility. A stage that never finished instead has `processing_failed` or `not_run` and a null result. This preserves processing success for a valid partial/review result.

## Contract and provenance mapping

| Design value | Existing authority and logical extension |
| --- | --- |
| Request and versions | `AnalysisMetadata` in the HTTP foundation; immutable context and independent revisions in [analysis-persistence](../../openspec/specs/analysis-persistence/spec.md). Retry preserves R; unchanged rerun uses a new R without incrementing input/context revisions. |
| Observations | `CheckObservation` defines execution/result/category/failure code. Check type, invoice/line/PO-line/field scope, compared values, tolerance, participants and applicability are logical extensions for 044/048, not fields already added to a release. |
| Source citations | `EvidenceReference` carries occurrence/document/source UUIDs, hash, location and text. Fixture §9 supplies source semantics; fixture occurrence/document keys are translated by the harness, never substituted for application UUIDs. |
| Corrections | Preserve original extraction and evidence plus persisted correction identity, corrected field path/value and authority reference. A corrected value is not falsely attributed to original source text; correction production belongs to 037. |
| Derived values | Stable derived ID, frozen context/snapshot, rule version, operation and input source/derived references; references resolve without cycles. This is separate from the closed source-location union. |
| Shared check | Context + PO-line + check-type identity, one result and explicit case/line participants. For C1=40 and C2=40 with eligible receipts=50: confirmed demand=80, shortfall=30. Both cases cite the same shared check; do not sum two 30-unit exposures. |
| Numeric policy | Fixture §§10–12: exact decimal arithmetic, supported capacities/scales, zero tolerance, per-line ROUND_HALF_UP, candidate completeness and scoped uncertainty. Preserve out-of-capacity raw input; no input rounding. |
| Duplicates and state | Fixture §§13–14: rejection remains detection history but changes demand in a new frozen context; prior clearance remains historical when stale, unchanged failed reruns preserve prior current analysis, and rejection cannot be reversed by late output. |

## Failure and budget walkthrough evidence

Inspected as design cases during 043 apply; no provider/network calls were made.

| Case | Required trace / disposition |
| --- | --- |
| Invalid extraction schema or invalid source reference | Reject before state merge; no repair call, no transient retry. Extraction/final-validation failure is permanent processing failure. Invalid matching proposals remain unresolved; invalid explanation claims use fallback. |
| Transient extraction timeout | Attempt 1 consumes one slot and at most 30 seconds; wait 1 second plus 0–250 ms jitter (or a longer fitting Retry-After), then attempt 2. SDK makes no extra attempts. An exhausted required extraction stage fails transiently and may reach job retry. |
| Six-attempt ceiling | Extraction attempts 1/2, matching 3/4 and explanation 5/6 exhaust slots; a seventh dispatch is denied before network access. The 180-second deadline can stop this sequence earlier because backoff/retrieval/validation also consume time. |
| Non-fitting Retry-After | Do not sleep beyond remaining time or dispatch beyond the deadline. Treat the operation as exhausted: extraction fails, matching remains unresolved, explanation falls back if time remains. |
| Explanation outage / invented citation | Preserve computed checks and use a deterministic summary with warning and actual attempted model metadata. No job retry follows a valid fallback result. |
| Deadline exhausted | At 175 seconds a provider attempt has at most 5 seconds; at 180 seconds no new call or completed result is accepted. Final validation must fit before the deadline. Record terminal deadline failure for this logical request. |
| Durable attempts | Executions 1, 2 and 3 each have at most six attempts. Proposed delays 5 then 15 seconds occur outside execution deadlines. Execution 4 is denied; 3 × 6 = 18 is an upper bound, not a promise that every slot can fit. Crashed executions consume an attempt even if provider response status is unknown. |
| Stale worker / late result | Only the valid lease holder persists output in 045. Application import in 039/050 rechecks request, revisions, active assignment and rejection before accepting; an obsolete result cannot close a case. |

## Acceptance and ownership review

| 043 acceptance clause | Delivered design evidence | Runtime handoff |
| --- | --- | --- |
| Node state/contracts | State table, finite sequence and sample paper trace | 044 boundary/stub models; 038 immutable request production; 039 validated import |
| Deterministic versus AI roles | Node responsibilities and exact-first matching | 046 extraction/validation, 047 matching, 048 deterministic rules, 049 explanation |
| Review branches | Missing-field variant; successful partial results; no human graph suspension | 044 routing; 037 corrections; 050 application policy |
| Provider boundary | Three typed operations, restricted inputs, untrusted data and credential-free stubs | 044 stubs; 046/049 real adapters |
| Provenance | Source/derived mapping, correction lineage and shared-check example | 046 extraction, 047 evidence links, 048 comparisons, 039 import |
| Retry policy | Approved caps, single retry owner, deadline and budget walkthroughs | 044 budget stubs; 045 durable jobs/leases; 046/049 adapter enforcement |
| No approval/payment tools | Restricted capabilities and application-only outcome authority | All workflow stories; 050 checks integration |

Maintained-spec review: [business-api-contracts](../../openspec/specs/business-api-contracts/spec.md) remains authoritative for distinct evidence identities, separate processing/freshness/outcome dimensions, check vocabulary and replay identity. [Analysis persistence](../../openspec/specs/analysis-persistence/spec.md) remains authoritative for immutable context, shared participation, late-result handling, fenced writes and rejection precedence. This design adds bounded stage contracts without weakening those requirements. 045 owns durable mechanisms; 043 does not claim their execution. No mock/UI behavior changes are part of this spike.

## Executable matching slice (047)

The separate [matching command](../../agentic-workflow/README.md#exact-first-matching-047)
now consumes original 046 snapshots plus recorded extraction output, local UUID
bindings, completeness declarations and supplied reviewer confirmations. It
replays evidence/correction validation without extraction model calls; PDF replay
uses the existing isolated Linux parser. It emits exact/reviewer links, logical
reference conflicts, usable receipt associations and conservative authoritative
candidate sets. Unknown and trustworthy-empty sets stay distinct. Receipt context
completeness is conservative at batch scope; conflict provenance retains all
potential PO keys for downstream handling.

The 044 sample graph and its stub contracts remain unchanged. The matching runner
supports an injected optional suggestion adapter under the shared budget; the
shipped CLI uses none, so it is credential-free. Suggestions remain unconfirmed
and cannot change authoritative candidates. Local completeness and confirmation
assertions do not prove current application authorization; all results retain
false production eligibility. See the [047 task](../../tasks/xSyncrAI-047.md) for
verification/review status. Receipt sums, shared demand, price/quantity/duplicate
checks remain 048; explanations 049; jobs/application import/clearance remain with
their owning stories. No receipt allocation or payment authority is introduced.

## Deterministic reconciliation slice (048)

The separate `reconciliation-v1` command extends verified extraction and matching
with a frozen batch registry and fixture-v0.1 deterministic checks. The
[048 design](../../openspec/changes/archive/2026-11-18-implement-deterministic-reconciliation/design.md)
owns the local boundary, pure pack modules, decimal precision, shared demand,
duplicate scope, replay, lineage validation and finite bounds. The
[workflow walkthrough](../../agentic-workflow/README.md#deterministic-reconciliation-048)
provides commands and limits. Results preserve original observations and supplied
rejection lineage; all checks remain advisory with false production eligibility.
The existing skeleton retains its explicit stubs. Application import, durable
processing, explanations and integrated clearance remain their owning stories;
local completeness and authority assertions are not production authentication.

## Grounded explanation slice (049)

The separate `explanation-v1` graph replays the original reconciliation request and
compares its recorded result before accepting facts. It creates canonical check
findings, origin-bound uncertainty notices, deterministic English sentences and
source/derived/correction/confirmation citation indexes. Shared checks retain one
finding with case/line references. See the [049 design](../../openspec/changes/archive/2026-11-18-generate-grounded-explanations/design.md)
and [walkthroughs](../../agentic-workflow/examples/explanation/README.md).

Optional explicit OpenAI presentation receives a minimal computed-fact projection,
not source files or raw evidence, because ID selection requires no source text.
Its only accepted output is selected/ordered canonical finding IDs. Required
failures and unevaluable checks cannot be omitted, notices are always retained,
and factual sentences are rendered locally. Invalid presentation or provider
outage retains the complete deterministic summary and warning. One shared budget
covers replay, presentation and final validation; deadline expiry emits no
completed result. No application import, browser delivery, durable processing,
reviewer authority, production clearance or payment action is introduced.
