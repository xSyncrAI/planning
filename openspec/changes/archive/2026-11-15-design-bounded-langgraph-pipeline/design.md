# Design

## Context

See [proposal](proposal.md) for motivation and [behavior contract](specs/bounded-business-analysis/spec.md) for requirements. The delivered `agentic-workflow/src/workflows/demo.py` uses a TypedDict state, a compiled graph and separately validated request/result models. It provides only `normalize_message` and `build_result`; its synchronous HTTP endpoint and one-shot CLI are diagnostics. There is no business runner or provider integration to extend in place.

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

043 apply publishes this contract into a maintained workflow-design document linked from architecture and the workflow README, then records a walkthrough matrix. Planning files are review input, not completion evidence. The following checks are future evidence, not results executed during proposal:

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

No runtime rollout or database migration. During 043 apply, add `docs/architecture/xSyncrAI-Bounded-Workflow-Design.md`, link it from the architecture and workflow README, and record design verification. Rollback consists of reverting those documentation edits; the diagnostic remains unchanged. Sync/archive occur only when separately requested.

## Open Questions

Provider/model and provider-specific token limits remain deferred to real adapter stories 046/049; credential-free contract validation does not depend on that selection. No unresolved product decision blocks the design spike.
