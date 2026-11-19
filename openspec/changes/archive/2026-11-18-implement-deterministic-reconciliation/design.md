# Design

## Context

See [proposal](proposal.md) for motivation and [delta](specs/bounded-business-analysis/spec.md) for behavior. The maintained [bounded design](../../../../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md) separates workflow observations from application outcome authority. `src/contracts/matching.py` currently wraps one extraction request/result with reference completeness, bindings and confirmations; it has no complete invoice registry or rejection state. `src/workflows/business.py` computes sample line arithmetic and labels other rules as stubs. The fixture contract sections 10–13 own reconciliation semantics. Synthetic generators and independent test oracles exist; they are evaluation tooling, never runtime rule dependencies.

## Goals / Non-Goals

**Goals:** a deterministic batch result usable by later explanation and integration work; independently testable pure rules; verified lineage across multiple case inputs; finite replay and aggregation costs.

**Non-Goals:** changing the skeleton's stub contract, live model calls, automatic fixture label consumption, case creation, production authorization, application result import, durable jobs, reviewer disposition or payment actions. No production-wide tolerance decision is introduced.

## Decisions

### 1. Separate versioned batch boundary

Add `src/contracts/reconciliation.py`, `src/reconciliation_worker.py`, a small reconciliation graph and pure rules under `src/workflows/packs/procure_to_pay/`. Use schema/graph `reconciliation-v1`, pack `procure_to_pay` with explicit pack version and immutable rule ID `fixture-v0.1-zero-v1`. The rule ID selects a fixed catalogue with zero tolerances and section 11 rounding; arbitrary tolerances are not request overrides. Unknown versions fail validation. Additive separation preserves existing command contracts; widening `business-skeleton-v1` would contradict its deliberate stubs.

The request has organization/batch/context version, a snapshot identity, explicit registry completeness and entries containing case identity, rejection state with supplied disposition reference when rejected, and a complete 047 matching request with its recorded result. Registry entry IDs are application UUIDs, not invoice business keys. Each extraction result must identify exactly one invoice owned by its entry; multiple entries/cases cannot reuse the same invoice occurrence. Reference-only/supporting documents remain available. Reject duplicate case IDs, conflicting source bindings and mixed organizations/batches/context versions. Preserve per-case request/input revisions; do not demand equal request IDs across cases.

Use a single canonical reference snapshot across entries: verify that reference document hashes, normalized records and application bindings agree, or reject rather than union incompatible views. Missing completeness declarations fail closed; explicit false is supported. The producer declares registry completeness and supplies rejection authority lineage. These are local trusted assertions, not authenticated application permissions. Rejected entries remain verifiable and present for duplicates; their lines do not enter active demand.

### 2. Verify recorded evidence and matching without providers

Reuse 047 replay helpers and deterministic matching derivation, sharing one enclosing execution deadline. Validate effective fields, corrections, reference conflicts, links, confirmations, authoritative candidates and receipt associations against recomputation. Do not dispatch optional suggestions; historical suggestions and telemetry may remain inspectable but cannot affect checks or count as current attempts. Do not rerun extraction models. Replay PDF proposals under the inherited Linux-only isolated parser. Canonicalize shared reference evidence once; cache replay only by complete immutable content and identity, never by filename.

Trusting schema-valid matching JSON would permit modified links or hidden uncertainty. Recomputing evidence-backed decisions makes the boundary reviewable and preserves existing 046/047 trust limitations. Do not silently clear original extraction findings when a supplied correction or identity confirmation changes the effective value.

### 3. Explicit check catalogue and prerequisites

Implement the complete fixture section 10 catalogue as pure functions over verified effective fields, links and batch indexes. Reuse existing validation findings instead of reparsing source text differently. Structure, field findings and required-field checks remain separate from processing errors. Distinguish absent/uncertain from established mismatches. A known PO supplier or line item contradiction yields the catalogue failure even though the matching link remains unresolved; simple missing links yield unable_to_evaluate. Detect unsupported currency/unit/repeated mapping with unsupported categories and block dependent comparisons without hiding independent arithmetic. No v0.1 policy non-applicability is declared.

Outputs use the released CheckObservation semantics for execution/result/category, without changing released HTTP envelopes. Each local check adds scope, participant case/technical-line IDs, compared values, applicability reasons, tolerances, rule version and references. Include invoice, line and reference findings; deterministic IDs derive from context plus scope/type and participant identity, with stable ordering. Final output remains advisory and `production_eligible=false` even when every applicable check passes.

### 4. Decimal arithmetic with bounded derived precision

Parse only already validated canonical decimal strings. Use a local Decimal context, never process-global precision or floats. For the proposed 1,000-line/reference bound, precision 64 covers maximum supported 12-digit quantity times 12-digit price (seven fractional places), two-decimal quantization and bounded sums with ample headroom. Trap unexpected inexact arithmetic outside the explicit line quantization; test maximum inputs and sums. Derived values are not clamped to stored input capacities. Canonical decimal strings cross the local JSON boundary; display rounding is separate.

Line expected amount uses HALF_UP to cents. Header expected total uses stated line amounts, explicit tax/shipping/discount, independent of line pass/fail. Exact unit-price comparison needs confirmed line, matching units and known USD invoice/PO currencies. Metrics retain exact price variance and quantity shortfall values with their own bases; never add overlapping exposures. A generic float calculator or per-invoice global rounding would lose required boundaries.

### 5. Aggregate demand once per shared PO line

Index logical usable PO lines and receipts using 047 reference keys and provenance; identical receipt repetitions count once. Establish receipt-limit trust separately from PO ordered-limit trust, preserving conflicts and completeness. An explicitly complete empty receipt set gives zero; incomplete/conflicted/malformed contributing context is unknown. Scope conservatively using potential keys from 047; a globally incomplete receipt declaration blocks coverage where completeness cannot be proved. A bad receipt does not automatically invalidate an otherwise trustworthy PO ceiling.

For each active invoice line derive confirmed, potential or unbounded demand using effective positive quantity, unit compatibility and authoritative candidate completeness. Within-invoice repeated mappings remove those lines from confirmed demand and contribute their supported summed quantity once as potential demand; retain their own unable_to_evaluate coverage and unsupported issue. A trustworthy empty set affects no target. Unknown/incomplete sets retain batch-wide uncertainty; scoped unknown quantity follows trustworthy candidates. An incomplete invoice registry is batch-wide unbounded demand, never zero omitted demand.

Evaluate each limit in contract order: untrustworthy limit; confirmed proven excess; scoped unbounded demand; confirmed-plus-potential within limit; otherwise uncertainty. Output one shared observation per context/PO-line/type, with confirmed participants, potential contributors and uncertainty references distinguished. Case summaries refer to that observation rather than copying financial exposure. No FIFO, allocation or reservation is introduced. This avoids a per-case calculation that lets two 40-unit invoices each pass against the same 50 receipts.

### 6. Duplicate detection over the same frozen registry

Group all entries, including rejected ones, by confirmed supplier plus exact invoice number. Exclude self by registry identity, not by invoice number or source filename. Preserve amounts, PO differences and evidence for review. Known pairs yield possible_duplicate even under other uncertainty. Otherwise apply section 13 uncertainty scope; a globally incomplete registry blocks a clean duplicate pass throughout the batch. Preserve duplicate observations for rejected entries but do not execute disposition logic or infer rejection from a duplicate pair. Stable persisted issue/resolution applicability is deferred to application-owned stories; local observation identity confers no resolution authority.

### 7. Final validation and finite execution

Use sequential stages: validate/replay, build indexes, invoice/line checks, shared checks/duplicates, assemble provenance, final validation. Bound stdin to 64 MiB, registry to 100 cases, aggregate documents to 256, aggregate normalized records and invoice lines each to 1,000, reference records to 1,000, and candidate edges to 5,000. Retain each nested 046/047 bound; aggregate counts include supplied copies so repeated snapshots cannot evade limits. Bound output to 64 MiB and reject overflow without truncation. Enforce one 180-second deadline across replay, aggregation and final serialization; nested helpers must use remaining time rather than reset budgets. No provider calls or retries occur. Preserve parser cancellation and reaping.

Final validation checks correlations, catalogue coverage, exactly-once shared checks, participant membership, compared values, deterministic outcomes, rule versions and acyclic derived lineage back to authorized evidence/corrections/confirmations. Wire validation alone is insufficient; use recomputation of deterministic facts without recursively invoking the whole runner. A failure returns sanitized stderr/nonzero with no completed stdout. These defaults can be tuned during implementation only if semantics stay unchanged and their verification is updated.

### 8. Fixture verification remains outside runtime

Add offline tests under `agentic-workflow/tests/reconciliation/`, credential-free walkthrough JSON and a test-only adapter from generated synthetic development inputs to application-style UUID-bound requests. The adapter reads runtime evidence only; a separate comparator reads evaluation labels after execution. Cover the relevant 017 development and 020 adversarial rule cases, explicitly reporting unsupported input formats and distinguishing rule-level from full PDF replay coverage. Do not import synthetic label/oracle functions into runtime rules. Expected outcomes must not be generated by the same production rule functions under test. Keep held-out/private roots untouched.

## Risks / Trade-offs

- Local completeness/rejection assertions are not authenticated -> document their lineage and keep false production eligibility; 038/039/050 own production assembly and import.
- Dependency 047 remains In Review -> do not archive or change its state; resolve any discovered contract mismatch before implementing a workaround.
- Batch replay increases cost and PDF remains Linux-only -> enforce aggregate limits/deadline and retain a host-compatible CSV walkthrough plus Linux PDF probe.
- Conservative uncertainty produces fewer passing checks -> expose scope and reasons; do not replace unknowns with zero.
- Older fixture documents include historical “not implemented” statements -> use task evidence and actual source to assess delivery; do not rewrite unrelated documentation snapshots.

## Migration Plan

Add contracts, rule modules, graph, command, examples and tests without database or HTTP migrations. Update the workflow README and maintained bounded design to identify the delivered slice, versions and remaining integration boundary. Validate existing diagnostic/skeleton/extraction/matching behavior, root contract checks and offline fixture comparisons. Rollback removes the additive runner/modules; no persisted state changes. Backlog progression follows implementation and review evidence, not planning completion.

## Open Questions

None blocking this proposal. Product-wide tolerances, live providers and production disposition authentication remain explicitly outside this standalone fixture-policy slice.
