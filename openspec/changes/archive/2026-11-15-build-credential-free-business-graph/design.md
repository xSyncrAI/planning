# Design

## Context

See [proposal](proposal.md) for motivation and the [043 design](../../../../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md) for stage contracts and approved budgets. Source inspection found a compiled two-node diagnostic in `src/workflows/demo.py`, closed Pydantic demo models, an independent contract consumer pinned to 7.2.0, and a one-shot `src.worker`. No business runner or provider exists. Existing tests verify actual graph order, isolation, correlation, HTTP errors and subprocess output; retain these checks.

Design is needed for the new business boundary models, provenance checks and execution budget ownership. The [delta](specs/bounded-business-analysis/spec.md) adds runtime skeleton requirements without changing the existing 043 contract.

## Goals / Non-Goals

**Goals:** Establish independently runnable business stage interfaces that 046–049 can replace, and test bounded behavior without services or credentials.

**Non-Goals:** No released transport envelope, durable consumer, application authority or production rule completeness. Full correction processing, multi-case shared reconciliation and real evidence HTTP retrieval remain downstream; preserve their logical slots and reject unsupported sample shapes explicitly.

## Decisions

### Separate runner and command

Add `src/contracts/business.py`, `src/workflows/business.py`, supporting stage/provider/budget modules as needed, and `src.business_worker`. Run from the workflow directory with `python -m src.business_worker < examples/business-request.json`. Reusing the diagnostic command or adding a business HTTP route would change released behavior unnecessarily. Construct the graph once per runner and create isolated state per invocation. Validate the request before invocation, then execute resolve, extract, validate/correct, match, checks, analysis, explanation/fallback and final-validation stages sequentially. Record actual executed stages. Errors terminate the runner; no human interrupt or checkpoint.

### Closed local models with foundation compatibility

Implement service-local closed Pydantic models; do not import backend Python. Verify metadata, source-reference and observation projections against the pinned release JSON Schemas, with semantic validators for cross-field invariants. Do not edit snapshots or publish a release because no HTTP API changes. Preserve distinct request/revision/concurrency/attempt identities. Deeply immutable tuples/frozen models or defensive copies protect nested frozen context; freezing only the outer model is insufficient.

The request contains metadata, a frozen single-invoice/single-line sample context, a bounded in-memory authorized evidence manifest and source records. Use application UUIDs, versioned source profiles and SHA-256 over declared canonical UTF-8 CSV content; parse that content to verify exact cited cells, identity and hash. Reject mismatches and references outside the manifest. Permit only validated normalized CSV in this initial adapter; unsupported formats fail explicitly. Allow at most 1 MiB stdin, 16 documents, 1,000 source records and 4,096 characters per field; reject excess rather than truncate. UUID translation is local sample preparation, never evaluation labels in runtime input.

Result sections follow 043: metadata, fields, links, checks, analysis, explanation, execution and lineage. Preserve exact raw text separately from typed decimal strings; internal arithmetic uses Decimal with fixture scale/capacity validation and per-line ROUND_HALF_UP. Derived references identify operation, contributors, context and rule version. Validate membership, acyclicity, check execution/result consistency, explanation support and every correlated identity before completion. Add explicit demonstration and per-observation method markers; model/prompt versions remain null for stubs.

### Honest sample semantics

Use 043's sample quantities: 2 units at 10.0000, line amount 20.00, zero tax/shipping/discount, supplied required identities/date, PO and receipt context. Compute line arithmetic from values; never read expected outcomes. Represent non-arithmetic matching/check demonstrations as declared stage stubs whose references and output schemas are validated. Stub responses belong to adapter construction, not arbitrary runtime expected-result fields. The result exposes stub limitations and always keeps production clearance eligibility false while stubs remain. This is a conservative demonstration guard; downstream real implementations retain 043's advisory eligibility policy.

Missing date/PO produces a successful review result with blockers, independent arithmetic and unable_to_evaluate dependent observations. Not-run/processing-failed observations have null results. Do not fabricate a full production check catalogue or implement shared quantity rules in 044. Preserve scope/participant/derived-reference structure for downstream use. Nonempty corrections are explicitly unsupported until authoritative correction consumption is implemented.

### Restricted adapters and one budget owner

Define typed extract/suggest/explain operations supplied only stage-specific data. Default extraction copies parsed source fields; optional scripted adapters exercise model-shaped responses and failures without secrets. Matching never accepts model confirmation; suggestions remain unconfirmed. Explanation accepts only supplied check/source references and falls back on invalid claims or outage. No tools, URLs selected by models, SQL, approval or payment operations.

A runner-owned monotonic budget counts before dispatch: 30 seconds maximum per attempt, one transient retry per operation, six attempts per execution and 180 seconds overall including resolution, waits and final validation. One extraction/matching/explanation operation each. Disable hidden retries; no schema repair. Retry only connection/timeout/rate-limit/server failures, using 1 second plus injected 0–250 ms jitter; honor longer Retry-After only if it fits. Use cancellable async adapter calls with remaining-time timeouts, including evidence resolution; synchronous default stubs are finite local work and checked before/after. Inject clock/sleep/random for tests; cancellation tests use a blocking cancellable fake. Reject completion after deadline even when the final stage overruns.

Required extraction exhaustion is processing failure; matching exhaustion leaves unresolved links; explanation exhaustion falls back if time remains. Sanitized failures include stage/code/retryability and attempt metadata, not evidence or stack traces. No three-attempt durable retry logic in this runner: 045 owns it.

### CLI and evidence

Read bounded stdin before JSON validation. Success emits exactly one JSON object, exit 0. Invalid input exits 2; execution failure exits 1; failures emit sanitized stderr only. Document module invocation directly; keep existing Make worker and HTTP diagnostics compatible. Test real graph execution and isolated repeats, changed arithmetic inputs, semantic tampering, review branch, stub labeling, provider budgets, fallback, deadlines and CLI subprocess behavior. Run the existing full workflow `make check`, plus aggregate contract verification when implementing.

## Risks / Trade-offs

- Duplicate local foundation models can drift → validate projections against pinned schemas and add semantic negative cases.
- Stub output can look authoritative → explicit method/demo fields, warnings and false production eligibility; documentation names downstream owners.
- New timeout abstractions can leave work running → cancellable adapters, cancellation tests and no unmanaged background threads.
- Small sample is incomplete → reject unsupported shapes, expose limits and leave production rules to 046–049.

## Migration Plan

Additive local modules and example only. No database migration or released HTTP changes. Roll back new modules/example/docs together; existing diagnostic continues independently. During apply, document the new command and bounded limitations in the workflow README and update 044 evidence/status only after checks. No unresolved product decision blocks this plan; real provider selection remains with 046/049.
