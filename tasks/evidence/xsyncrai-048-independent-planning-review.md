# Independent planning review: xSyncrAI-048

Reviewed November 16, 2026. **Changes required before this plan is ready for implementation handoff.** This is an independent planning review, not policy approval or runtime acceptance. 048 remains **To Do**, with implementation blocked on 047. Planning may continue.

The reviewed branch is `docs/xsyncrai-048-rules-plan`, HEAD `4d2f2b2b72830afae7c0efbf83836aa986c30c05`. The four local artifacts are untracked: [proposal](../../openspec/changes/implement-deterministic-reconciliation-rules/proposal.md), [design](../../openspec/changes/implement-deterministic-reconciliation-rules/design.md), [tasks](../../openspec/changes/implement-deterministic-reconciliation-rules/tasks.md), and [spec delta](../../openspec/changes/implement-deterministic-reconciliation-rules/specs/reconciliation-rules/spec.md). They were reviewed as present, not inferred from the tracked diff.

Sources include project README/task/workflow instructions; current backlog JSON; [043 design](../../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md), [maintained workflow spec](../../openspec/specs/bounded-business-analysis/spec.md), [044 contracts](../../agentic-workflow/src/contracts/business.py), runner and evidence source; foundation `CheckObservation`; [fixture contract](../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md), both public manifests, governing fixture input/expectation/rendering/generation/adversarial specifications and archived D16; and the [preparation pinned at 9691896](https://github.com/xSyncrAI/planning/tree/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048), including its inventory and independent review/closure records. No applicable AGENTS.md was found. Preparation evidence is historical evidence with disclosed limits, not a new runtime result. The current contract differs from the preparation baseline only in the documented §8.4/§17.2 intake changes; the cited rule clauses remain unchanged.

## Prioritized findings and bounded closure

### F1 — P1: PDF exclusion silently removes rule acceptance coverage

**Locations:** design Non-Goals, D7 final sentence, D10 V3 and exclusions; tasks 7.1–7.3; delta “Conformance test boundaries.”

“PDF-path observations are outside 048” is too broad. Extraction quality belongs to 046, but the rules still need to evaluate PDF-origin fields, verified-item status, candidates and citations. In particular, controlled DC38/DC39 exercise candidate completeness that CSV-only tests cannot reproduce: an unverified extracted item must not narrow the supplier's candidate scope. DC16 exercises the injected unmatched PO; source text must remain the printed value, separately from the injected extraction value. These are rule inputs and expectations, not a requirement to implement PDF extraction in 048.

The renderer specification explicitly supplies downstream checks for DC16/DC38/DC39 and requires PDF-path semantics to retain the CSV results where paths correspond. Real-provider paths comprise 15 v0.1 and 10 v0.2 invoice runs. Their provider accuracy/end-to-end scores may be owned elsewhere, but a plan must identify that owner and retain downstream rule/provenance coverage. Controlled outputs belong in a separate recovery/control suite and must never count as real-provider extraction evidence.

**Closure:** replace the blanket exclusion with a coverage matrix separating CSV rule conformance, controlled-PDF rule conformance, PDF-origin provenance/candidate tests, and real-provider extraction/integration ownership. Include DC16 and DB16/DC38/DC39 and their complete shared context; add a strict mutation rejecting a non-null code on DC38's passing `required_fields`. Keep actual provider execution outside 048 if desired, with a named handoff and no claim it ran. The preparation's DC38 miss is a disclosed limitation to close in the future harness, not evidence of cross-path code verification.

### F2 — P1: blanket precision-signal handling conflicts with required rounding

**Locations:** design D5; tasks 2.2; delta “Exact decimal arithmetic” and “Precision failures and wire values.”

The exactness objective and arbitrary-precision integer strategy are sound. However, trapping every `Inexact`/`Rounded` signal and failing on any precision signal also catches intentional half-up quantization. An independent small Python probe with precision 31 and both traps enabled raises `Inexact` for `0.125 -> 0.13`. The delta simultaneously requires this operation to pass. Adequate precision alone does not prevent that signal.

Normalization and `int(value × 10^scale)` must also be context-independent; calling Decimal normalization/scaling under the default context can round before the integer exists. State how coefficient/exponent conversion avoids that, rather than assuming arbitrary-precision integers repair an already rounded conversion.

**Closure:** distinguish unexpected loss of exactness from the deliberately rounded expected-line quantize. Trap exact parsing/conversion/products/sums/metrics, permit only the specified half-up operation in a suitably sized context (or an equivalent integer operation), and verify both legitimate rounding and an injected unexpected trap. Specify **`execution_state="processing_failed", result=null`**, never `result="processing_failed"`; retain independent checks and define how dependent computations are blocked. Missing/invalid source values remain ordinary validation/prerequisite states, not precision processing failures. Existing foundation/044 vocabulary supports this; no new result value is needed.

### F3 — P1: proposed input/output contract is not yet sufficient for downstream use

**Locations:** design D3–D6; tasks 1.4, 2.1, 6.1–6.2, 8.3.

D4 correctly calls itself a consumer proposal and says 047 has no plan. The later promise that any difference is “adapter-only” and cannot change the spec is premature. Semantic omissions cannot be fixed by reshaping data. The proposed unresolved PO reason list, for example, does not explain how a supplied PO belonging to another supplier retains the evidence for `po_supplier_mismatch`. A trustworthy boolean alone does not retain 043's candidate completeness/uncertainty basis or distinguish an established empty set from absent/untrustworthy candidates.

The output mapping also leaves important identities and evidence unspecified:

- 043's applicability basis is absent from the proposed output description. Preserve confirmation method/evidence, candidate trust basis and source/correction origin through resolvable references, without asking rules to match or confirm anything.
- `field:<scope>:<name>` collides for quantity on lines 1 and 2. Generic `invoice` subjects also need an explicit enclosing case/check/code namespace. Batch-reference subjects have no definition. A digest cannot replace the inspectable finding it identifies.
- D3's named operand inventory omits duplicate candidate identities and their amount/PO operands, although the delta requires those differences. Field/structure/reference findings need typed payloads, not a numeric-only interpretation of “exact compared values.”
- D16 item 6 reference findings must retain the reference key, conflicting columns, all conflicting rows/cells, affected PO lines/cases and blocked checks. Category/code/subject/digest alone is insufficient for 049 explanations and 039/050 import/review.
- Shared observations need one canonical context/PO-line/check subject. Per-request check IDs may be useful envelopes, but must not cause separate case requests to create multiple physical shared results. Define that mapping explicitly.

**Closure:** provide a compact per-check input/output matrix covering all 14 checks plus field and batch findings; include required operands, applicability, codes/categories, unknowns and evidence. Define collision-free subject namespaces and a canonical shared identity independent of case request identity. Demonstrate two lines with the same field error, two different invoice issues, a conflicting receipt with both source rows, an unsupported PO currency, a supplier-mismatched PO, a trustworthy empty candidate set, and a duplicate with different amount/PO. Confirm or amend this proposal with 047; allow a reviewed semantic plan amendment if its delivered contract differs. Do not create missing information in an adapter.

### F4 — P2: the delta does not fully encode the separate S7b decision or D16 metric convention

**Locations:** design D6/D8/D9; delta “Closed codes and prerequisites,” “Discrepancy metrics”; tasks 1.3/2.3.

D8/D9 correctly make S7b narrow and optional. The delta still unconditionally requires the contract-named reason wherever one exists, and contains no explicit repeated-line exception. Adding only a scenario to the maintained gate requirement is weaker than making the intended precedence explicit in normative text. DC60 must retain its missing-required-field code; DC61 L1's null code needs the separate S7b decision. The decision-gating requirement is useful but does not itself define that precedence.

“Invoice value is always eligible” also differs from D16 item 7's emission convention: invoice value accompanies an emitted price or quantity metric. D3/D7 promise strict D16 metric inventory. Without a qualification, the delta permits extra metrics on clean lines or unavailable quantities. Price metrics additionally require comparable USD currencies and sufficient operands. Shortfall and unsupported-quantity metrics need their actual formulas and emission conditions; “all demand confirmed” alone does not require a failing coverage check or forbid a ceiling-excess metric.

**Closure:** make S7b a conditional, narrow normative exception in the delta and proposed maintained requirement, retaining DC60 and all structure findings. Align metric formulas and exact emission inventory with D16, including accompanying invoice value, exactly one participant who is confirmed for unsupported quantity value, a single qualifying coverage shortfall, and no ceiling-excess metric. Record D16 convention adoption and exact arithmetic/test-design decisions separately from R1/S7a/S7b before calling the oracle final. Their inclusion in an unapproved plan is a proposal, not adoption.

### F5 — P2: verification examples need sharper boundaries and inventory definitions

**Locations:** design D10; tasks 2.2, 7.3, 8.1.

Testing 1, 1,000 and 100,000 identical maxima is useful for carries and gross scaling costs, but does not prove arbitrary-size exactness. Shuffling identical operands adds no order-sensitivity coverage. Running 100,000 full Pydantic participants merely to test summation can be costly without testing a new semantic boundary.

“All development cases ... at their initial stage” also needs an explicit membership rule: DC69 is introduced only by AS10, not in DB1's initial registry. It must not be silently added to initial demand/duplicates or silently counted as tested.

**Closure:** use small N values around decimal carry transitions (such as 9/10/11 and 999/1000/1001), mixed magnitudes/scales and operand permutations; cover money totals with discount subtraction and zero/cancellation; keep a lightweight 100,000-term arithmetic test or report its cost separately. Establish arbitrary-size exactness by reviewing the unbounded integer algorithm/context-sizing invariant, with finite tests as regression evidence. Test the per-invoice-cap total vector algebraically, without materializing billions of lines. Define initial membership and a separate frozen post-ingestion DC69 snapshot, without claiming AS10/AS15 execution.

V2's independently constructed worked examples and V3's strict mutation tests are the right complementary layers. Preserve all §8 vectors and contract boundary examples. V4 correctly tests DB23 with DC78 rejected in a new snapshot (demand 60, receipts 80; rejected record still in duplicate history) and unchanged DB21 rule output after resolution. Neither proves authorized decisions, stale states, rerun ordering or imports. A test-only mapping of `because` tokens is appropriate if actual prerequisite identifiers are compared; it must never supply runtime answers. Keep document-plus-record grouping, and reject duplicate physical observation keys before building lookup maps.

### F6 — P2: tracking and prerequisite sequence need one authoritative route

**Locations:** proposal preparation dependency/capabilities; tasks 1.1–1.3; design D9/Migration Plan.

The missing local `tasks/xSyncrAI-048.md` is real. The pinned preparation has the canonical To Do record and index row, with “OpenSpec change: None yet.” Waiting for its authorized merge avoids a competing copy, but leaves this plan undiscoverable from current local task tracking until then. The proposal mistakenly refers to task “0.3”; the actual follow-up is 1.2. The plan also alternates between a separate maintenance change and adding the maintained-spec delta to this change.

**Closure:** choose one documented route: merge the preparation through its separately authorized workflow, then update its existing task and index link via 1.2; until then retain pinned links and explicitly identify the missing local link as pending. Do not invent a second task or copy the preparation evidence. Choose one owning change for the contract clarification and maintained-spec delta, with cross-links rather than duplicate requirements. An ancestry test is sufficient only for a merge retaining the pinned commit; if squash is allowed, document content-equivalence verification instead of treating ancestry failure as missing content. Do not merge anything during this review.

Keep backlog/task/index **To Do** with a textual 047 implementation block. The OpenSpec CLI's artifact status `in-progress` is not the backlog story status. Planning, preparation integration and owner decisions can proceed before 047; runtime groups remain blocked. Final oracle acceptance additionally needs explicit adopted decisions, their maintenance changes, non-provisional rule version and executed scoped verification.

## Policy and exact-clause assessment

**R1 core recommendation: adopt the known-value/link separation through an owner decision. This report does not adopt it.** The strongest rationale is the existing separation of raw sources and confirmed links, supported by AS08–AS09's unexecuted expectation; agreement with authored labels alone is insufficient. Presence reading changes 22 observations on 13 cases across paths; confirmation reading changes 37 on 17. No initial labeled outcome changes, but that does not remove the check-level semantic decision.

D9's exact changes correctly target the current clauses:

| Clause | Verified proposed edit |
| --- | --- |
| §5.4 Missing issue cell | Replace `none; required fields are caught by the gate (§10.3)` with `none; known-value items are caught by required_fields, and link items by their link checks (§10.3)` (retain code formatting). |
| §6 Gate legend | Append `✓ alone marks a known-value item. A parenthetical marks a link item, satisfied by its link check rather than by the cell.` |
| §10.2 required_fields prerequisites | Replace `Gate fields of §6.1` with `Known-value items of §10.3`. |
| §10.3 | Replace the whole section with the pinned PR1 replacement; remove the old missing-gate-field sentence. Do not append around it. |
| §14.6 first paragraph | Append `A confirmed link satisfies its link item (§10.3). It does not make an absent source value present (§7.4), or correct a malformed one.` |
| §15 last row title | Replace `Missing gate field + otherwise clean` with `Missing known-value gate item + otherwise clean`. |
| §20 | Record the adopted parts/date and zero reviewed-development label/catalogue/golden changes, with sealed semantic compatibility explicitly unverified. |
| Maintained gate requirement | D9's proposed MODIFIED text enumerates known-value fields and conjunctive supplier/PO/every-line link checks; retain the missing-date scenario and add blank-PO coverage. Apply through the selected maintenance workflow only after approval. |

The pinned §10.3 replacement enumerates invoice number/date/currency/tax/shipping/discount/total and each line's number/item/quantity/unit/price/amount; unknown known-value items yield `unable_to_evaluate`/`missing_required_field`. The gate additionally requires passing supplier, PO and every PO-line link check. It expressly preserves §5.4 input findings, compatibility dependencies and every §14.5 condition: passing this gate alone never clears a case. The pin makes the referenced replacement exact, though inlining it in the eventual maintenance delta will make review easier.

This resolves W1/W2's column/prerequisite ambiguity; W3/W5/W6's field/link/gate ambiguity; W7's raw-versus-confirmed conflict; W8's example terminology; W9's incorrect attribution of a check result to the gate; and W10's reliance on archived D16 to amend governing text. W4 needs no edit because blank remains a defined link state. This assessment is conditional on applying the complete replacement, including its final safeguards, and resolving F4's S7b precedence; no current contract has been changed.

**S7a recommendation, independently of R1:** adopt the exact D9 addition to §10.2 `po_link`: “A valid `po_number` that resolves to no PO in the snapshot leaves this check `unable_to_evaluate` (`missing_po`). The source value stays present and is not reclassified as unknown.” Add its change-log entry and maintained Check-dependencies scenario. This needs no invented failure code and does not reclassify valid raw text as missing.

**S7b recommendation, independently of R1/S7a:** adopt D9's optional §10.3 addition, narrowly: repeated `line_number` within one invoice makes checks keyed to that line number unavailable with no reason code; that takes precedence over `missing_required_field` at that key only; the `repeated_line_number` finding remains; no other structural failure is affected. Encode the same exception normatively in the proposed maintained requirement and local delta. DC60's conflicting invoice date still gives invoice `record_structure=fail`, invoice `required_fields=unable_to_evaluate/missing_required_field`, and passing line required-fields checks. DC61 gives failed structure, passing invoice required-fields, and unavailable/null-code L1. Keep DC61 visible if the owner defers S7b.

**S5/G2 recommendation:** keep both deferred. Under R1, excluding source link cells from required_fields does not prescribe all invalid-identifier link outcomes. §5.4 findings remain open and block clearance; existing confirmation/candidate routes still govern. G2 would be new policy requiring its own versioned change and fixture evidence. Neither is secretly decided here. No byte/digest-preservation fact proves semantic compatibility with unseen sealed labels; none is asserted.

## Gated counts and overlap

An independent parse of the pinned inventory reproduces 31 CSV link-affected required-fields rows: 29 change from pass under confirmation reading, while DC24 L1 and DC61 L1 are already unavailable. D7's 29 comprises 23 v0.1 and 6 v0.2 observations. The CSV-only gated union is correctly **29 + 3 + 1 = 33 distinct scoped check expectations**.

The sets are disjoint as full keys: R1 gates `required_fields`; S7a gates invoice `po_link`; S7b gates DC61 L1's required-fields code, outside the 29. They overlap in cases: DC18/DC20/DC22 each contribute R1 and S7a keys. Do not describe 33 as cases, independent trials or approved passing checks. DC24 L1 is an ungated missing-known-values control.

Across the pinned affected-path inventory, R1 adds four real-provider PDF keys (DC14 invoice/L1 and DC15 invoice/L1) and four controlled keys (DC16 invoice/L1 and DC38 invoice/L1), giving 37 potential result differences. Presence reading changes 17 CSV + 3 real PDF + 2 controlled PDF = 22. Including controlled DC16's S7a invoice key makes that decision's cross-path set four. With S7b's one key, the corresponding cross-path decision union would be **42**, distinct from the CSV 33. These are inventories of expectations, not executed path coverage or a complete suite denominator. DC39's confirmed-link required-fields observations are ungated; its shared uncertainty behavior is still essential coverage.

Evaluate and report every gated key with observed/labeled values, owner-decision tag and exclusion from approved-conformance counts. Fail on undeclared discrepancies, missing/extra observations and gated-set drift. A predecision run can pass its reporting/comparator checks while overall oracle acceptance remains blocked and the version provisional. Pending-render slots are handoffs with no result, never additional observations. AS08–AS09 have no executed replay or staged check-level labels and add no passing observations.

## Ownership and packaging assessment

The proposed pure `src/rules/` plus local `contracts/rules.py` is a reasonable way to preserve 044's narrow sample, `sample-v1`, diagnostic behavior and regression tests. Widening sample Literals would not create production compatibility. Reuse foundation projections and source/derived reference semantics where compatible; a small new production schema is justified by materially different scope. Avoid copying the runner, provider budgets, sample outcome logic or preparation evaluator. 043 is a logical contract, so an adapter should map into its logical checks/lineage, not pretend the production result fits 044's one-line BusinessResult.

The intended boundaries are otherwise correct: 047 supplies matching/confirmation/candidates; 048 evaluates exact frozen predicates and receipt eligibility without allocation; 049 explains structured findings; 039/050 and the application own eligibility integration, outcomes, freshness, disposition and import. The unowned replay gap remains visible and cannot be closed by changed-snapshot rule tests.

## Separate owner recommendations

| Decision owner | Recommendation and required record |
| --- | --- |
| Fixture-contract owner: R1 | Decide S1–S4/S6 explicitly using the complete replacement above; retain development-only no-change and unverified-sealed boundaries. |
| Fixture-contract owner: S7a | Decide the unmatched-present-PO convention separately; record §10.2/scenario/log changes. |
| Fixture-contract owner: S7b | Decide null-code precedence separately, or retain DC61 as unresolved and reported. Preserve the DC60 contrast. |
| 048/test-design owner | Decide D16 metric/meaningful-cause conventions and §8 exact arithmetic; close F2/F4/F5 and version these choices. |
| 047 and 048 owners | Confirm/amend D4 with evidence-bearing candidate completeness and mismatch states; close F3 without turning rules into matching. |
| 046/048/integration owners | Assign the path matrix in F1; keep controlled and real-provider evidence separate and PDF-only rules visible. |
| Delivery/maintenance owner | Choose the single preparation-merge/task-link and contract/spec-maintenance route in F6. |
| Replay integration owner, still unassigned | Assign cross-story replay execution/scoring before claiming scenarios 6/13 end to end. This does not block frozen-rule planning. |

None of these recommendations is an owner decision or authorization to implement, merge, sync, archive or mark Done.

## Verification and preservation

Read-only checks passed: strict validation of this OpenSpec change, backlog Markdown/JSON consistency, and `git diff --check`. OpenSpec listed 22 unchecked tasks. These structural checks do not resolve semantic findings. Independently recomputed the inventory counts above and demonstrated the intentional-quantize/trap conflict; no production rule implementation or fixture acceptance exists to execute.

Preparation validator/runtime/demo/provider/replay suites were not run in this review; historical closure results were read with their limits. No private or sealed material was accessed. The only new file is this independent report. Planning artifacts, runtime, maintained contracts/specs, fixtures, goldens, statuses and the preparation branch were not modified. No implementation, policy approval, commit, push, sync, archive or Done action occurred.
