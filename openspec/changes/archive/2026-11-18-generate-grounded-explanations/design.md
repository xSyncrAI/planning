# Design

## Context

See [proposal](proposal.md) for motivation and [delta](specs/bounded-business-analysis/spec.md) for behavior. Existing `business.py` validates a tuple of check IDs/results and has scripted fallback; its `Explanation` only supports stub/fallback methods. Real 048 results instead contain batch checks, participants, exact compared values, blockers and a provenance DAG. `ReconciliationRunner` verifies extraction/matching evidence and recomputes final checks; `reconciliation_worker.py` provides a bounded one-shot command. `Budget` already supports injected attempt contracts, one operation per stage, transient retries and a common deadline. The extraction provider demonstrates explicit configuration and structured-response handling.

User-confirmed November 18, 2026: structured claims, deterministic factual sentences, optional model selection/ordering, failure-first coverage, shared findings, complete fallback, separate runnable slice and semantic grounding tests. These choices refine the existing 043 architecture; they do not change rule policy. Dependency 047 is still In Review.

## Goals / Non-Goals

**Goals:** Make the complete 048 check catalogue understandable and traceable without trusting model prose; keep verified business output immutable; offer an optional real-provider presentation path using the existing execution limits.

**Non-Goals:** Arbitrary prose or causal hypotheses, new business arithmetic/tolerances, current application authorization, new evidence retrieval, HTTP/UI delivery, jobs, persistence, dispositions, clearance integration or payment. Citation output is structured data for later application navigation, not invented URLs or file paths.

## Decisions

### 1. Add an isolated explanation-v1 envelope

Add `src/contracts/explanation.py`, `src/workflows/explanation.py` and `src/explanation_worker.py` following existing naming. A closed request carries `schema_version=explanation-v1`, the original `ReconciliationRequest` and its recorded `ReconciliationResult`. Reject unknown fields/evaluation metadata. Verify/recompute using `ReconciliationRunner.run(..., budget=budget)` and compare the recorded result structurally before building claims. Never trust a self-consistent serialized result without replay. No extraction or matching model calls are repeated; recorded extraction replay uses the existing verifier/parser boundary.

Output retains the unchanged reconciliation result plus canonical findings, case-to-finding references, rendered explanation, warnings, versions and explanation execution metadata. Use a separate envelope instead of altering `reconciliation-v1`, its no-provider guarantees, or the skeleton. Preserve organization/batch and per-case request/revision identities. An imported snapshot proves local consistency, not present application authorization or freshness.

Compile a finite LangGraph sequence: `verify_context --> build_claims --> build_deterministic_draft --> present_or_fallback --> validate_result`. Record executed steps and graph/renderer/schema versions. Output methods distinguish `deterministic`, `model_selected` and `deterministic_fallback`; warnings distinguish dispatch failure, invalid presentation and skipped presentation limits. The graph returns no partial completed result on failure.

### 2. Build canonical facts before presentation

Create one canonical finding per verified check, keyed by that check's stable ID in the frozen context. Store check type/result, subject/scope, participant identities, exact `compared` strings, tolerance, applicability, codes, issue category and provenance IDs. Resolve references through the verified DAG to source locations and correction/confirmation authority; do not synthesize a source for an absent field. Retain the full check set and original observations even when a concise presentation omits routine passes.

Create deterministic blocker/uncertainty notices bound to the result's existing blockers, field findings and unresolved links. Deduplicate by origin, not by display text. These notices are always rendered outside provider selection, so a model cannot omit a blocker lacking a direct check reference. All fail and unable-to-evaluate check findings are mandatory selections. Default presentation includes those plus passing findings relevant to affected subjects; clean cases receive passing check summaries with the complete detail still available. Define relevance deterministically as sharing a case participant with a mandatory finding; with no mandatory findings, include all passes.

Use a versioned English renderer with explicit templates for every emitted fixture-v0.1 check type and status. Numeric content is copied from checks; any formatting preserves its exact value and units. Do not recompute exposure in the renderer. Generic safe templates identify check type, result, reason and compared values when a specialized sentence adds no value; unknown future check/rule versions fail closed. This avoids a second business-rule engine and unrestricted prose entailment validation.

### 3. Make optional AI a bounded presentation operation

The wire response contains only an ordered list of canonical check-finding IDs. No sentences, values, source IDs, causes, actions or new grouping fields are accepted. Validate uniqueness, membership and mandatory coverage. Selection of optional passing findings is permitted; enforce severity buckets (fail, unable_to_evaluate, pass), retaining provider ordering only within a bucket. Required notices precede passing detail. Reject the entire invalid response, rather than quietly salvaging it or asking for repair. Sentence content and source links always come from the canonical catalogue.

Provider input is a bounded projection of check findings, required IDs, minimal case display identifiers. No raw evidence excerpts are necessary for ID selection; citations remain in canonical output. Exclude credentials, evaluation labels, paths, full unrelated documents and unrelated EML text. Untrusted evidence remains data. No tools or retrieval are exposed. Compared with free prose plus citation validation, this approach can prove that the rendered facts agree with supplied checks. Its trade-off is limited stylistic benefit from the model; deterministic mode remains useful by itself.

### 4. Preserve shared finding semantics

Batch findings own shared check IDs once. Per-case indexes point to those IDs without copying their exposure into independent findings. Templates retain confirmed/potential/unbounded participant roles and identify a shared shortfall explicitly. Duplicate-candidate findings preserve possible-duplicate wording, including rejected counterparts, without claiming fraud or applying dispositions. Never add price and quantity metrics, or treat an uncertain candidate as confirmed.

### 5. One budget covers verification through emission

Construct the budget before reading stdin and pass it through replay, catalogue construction, provider operation, rendering and validation. Use the existing 180-second deadline, six-attempt execution cap, at most two explanation attempts and 30 seconds per attempt. This standalone slice makes at most two real calls; historical upstream attempts are retained separately and are not dispatched or counted again. A future integrated runner must pass the same budget rather than create a new one at this stage.

Build the deterministic draft before provider dispatch. Default mode makes zero calls and records null model/prompt metadata. Explicit OpenAI mode uses a new explanation-specific settings adapter with root `.env`, process precedence, `OPENAI_API_KEY` and `SYNCRAI_EXPLANATION_MODEL`; do not couple model selection to extraction settings. Missing credentials/model or unsupported model configuration fail before dispatch. Reuse the installed SDK and existing structured-response/retry conventions, with SDK retries disabled, cancellable requests and no tools. Implementation must verify SDK details against its installed version before adding the adapter.

Transient connection/timeout/rate-limit/server failures alone get one retry with the existing bounded backoff. Refusal, incomplete response, invalid schema or unsupported selection immediately use the deterministic draft with a sanitized warning. Record actual dispatched model, returned model when available, prompt version, attempts and usage even on fallback; distinguish unavailable metadata from invented values. No automatic durable retry follows successful fallback. Deadline exhaustion, invalid input/replay or invalid final result remain processing failures, never fallback success.

### 6. Bound resources without dropping findings

Proposed enforced defaults: 64 MiB stdin and completed output; retain 048's 100-entry, 256-document, 1,000-record/line/reference and 5,000-edge limits; at most 10,000 canonical findings/notices. Reject oversized deterministic work explicitly. For presentation, cap the serialized provider projection at 64 KiB, estimated input at 12,000 tokens and output at 8,192 tokens, using the existing conservative token-estimation approach where applicable. Check limits before dispatch and reject oversized responses before merging. A projection over its limit skips the provider with a warning and keeps complete deterministic output. Never truncate mandatory findings or chunk into extra operations. Validate finite caps against representative maximum fixtures during implementation; any changed default must remain explicit in documentation and tests.

### 7. Validate completion independently of presentation

Final validation compares preserved reconciliation facts to the verified result, checks catalogue identities and coverage, resolves every reference, verifies case indexes/shared uniqueness, and re-renders selected canonical facts to check sentence equality. A caller cannot mutate a sentence, value, reference or participant and still pass. Keep validation within the common deadline; serialize before the final deadline/byte check and emit only one complete JSON result. Failures use sanitized stderr/nonzero exit and no completed stdout.

### 8. Verify semantics and demonstrate the intended experience

Offline tests cover clean, price/arithmetic discrepancy, missing required values, unsupported units/currency, ambiguous matching, incomplete registry, corrections, duplicates and shared cumulative shortfalls. Mutation tests use real references with wrong meaning/numbers, omit uncertainty, invent IDs/causes, duplicate shared exposure and alter final sentences. Exercise prompt injection, schema/refusal/truncation, transient retry, call-cap exhaustion, deadline at each stage, limits and sanitized errors. Use fake providers/time; no credentials required.

Add synthetic walkthroughs under `examples/explanation/` and documentation of the command and source-resolution data. Reference the Case detail mock's grounded explanation and Invoice/PO/Receipt comparison, especially Apex's receipt link; UI clicks are deferred to the review workspace story. Add a separately invoked development evaluator over a declared small case set with user-selected model and spending ceiling, no default live calls. Labels enter only the external comparator. Report validity, mandatory coverage, fallback rate, latency, attempts and usage; measure selection utility separately from mechanically guaranteed sentence grounding. No live call is authorized by creating this proposal.

## Risks / Trade-offs

- Replaying evidence adds latency and Linux-only PDF requirements → reuse parser isolation, common deadline and existing Linux probe coverage; demonstrate CSV offline on the host.
- Template coverage can lag new checks → explicit check/version registry and coverage tests for every fixture rule output; fail closed on unsupported versions.
- Large batches exceed provider caps → skip optional AI with a visible warning, preserving complete deterministic results within execution bounds.
- Restricted AI offers modest narrative freedom → prioritize enforceable factual correctness and evaluate whether ordering improves usefulness.
- 047 review is outstanding → leave its status unchanged and state the limitation in delivery evidence; do not claim integrated acceptance.

## Migration Plan

Additive local command and internal contracts only; no migrations, released HTTP schema or existing command changes. Document deterministic invocation first and explicit provider setup second. Rollback removes the new command/adapters and leaves 046–048 intact. Implementation updates the service guide and relevant architecture implementation notes without rewriting historical design decisions.

## Open Questions

No blocking scope questions remain. Exact sentence wording and the development evaluation's model/case count can be finalized during implementation; live execution still requires a concrete case set and spending ceiling.
