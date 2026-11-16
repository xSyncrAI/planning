# Independent targeted re-review: xSyncrAI-048 planning

November 16, 2026. This addendum supplements and preserves the [original independent report](xsyncrai-048-independent-planning-review.md). Reviewed all four revision-2 artifacts on `docs/xsyncrai-048-rules-plan`, HEAD `4d2f2b2b72830afae7c0efbf83836aa986c30c05`: [proposal](../../openspec/changes/implement-deterministic-reconciliation-rules/proposal.md), [design](../../openspec/changes/implement-deterministic-reconciliation-rules/design.md), [tasks](../../openspec/changes/implement-deterministic-reconciliation-rules/tasks.md), and [spec delta](../../openspec/changes/implement-deterministic-reconciliation-rules/specs/reconciliation-rules/spec.md).

**Overall planning readiness: CHANGES REQUIRED.** The revision substantially addresses the original review. F1, F5 and F6 meet their bounded planning closure criteria. F2–F4 retain the specific gaps below. These verdicts assess proposed plans, not executed coverage or policy approval. **048 stays To Do and blocked on 047.** Planning readiness would not authorize implementation or adopt any owner decision.

| Original finding | Verdict | Remaining boundary |
| --- | --- | --- |
| F1: paths and gated coverage | **PASS** | Correct 33/5/4 inventory and proposed path separation; handoffs remain unaccepted dependencies. |
| F2: exact arithmetic and failures | **CHANGES REQUIRED** | Finish scale/sign representation and reconcile arithmetic alternatives and failure propagation. |
| F3: interfaces and identities | **CHANGES REQUIRED** | Missing PO-line issue subjects, incomplete reference-finding namespace, and repeated-mapping input detail. |
| F4: precedence and metrics | **CHANGES REQUIRED** | Narrowly align S7b/proven-failure/processing precedence and explicitly record the new processing convention under T2. |
| F5: verification and membership | **PASS** | Appropriate planned independent layers and DC69 boundary; no tests or replays executed here. |
| F6: delivery route | **PASS** | Workable merge/squash, pending-link and separate-maintenance route; none performed. |

## F1 — PASS: independently checked path inventory and proposed coverage

I independently enumerated full keys from the preparation's validation inventory at `9691896671f5c8804639e4663c18f679c59b31dd`, selecting the pass-to-unavailable R1 alternatives and separately adding S7a/S7b keys. This does not reuse the revised plan's totals as the answer.

| Path | R1 required-fields keys | S7a invoice po-link keys | S7b code key | Distinct union |
| --- | --- | --- | --- | --- |
| CSV | 29 (23 v0.1, 6 v0.2) | DC18/DC20/DC22: 3 | DC61 L1: 1 | **33** |
| Controlled PDF | DC16 invoice/L1 and DC38 invoice/L1: 4 | DC16 invoice: 1 | 0 | **5** |
| Real-provider PDF | DC14 invoice/L1 and DC15 invoice/L1: 4 | 0 | 0 | **4** |

The keys are disjoint within each union because check type, case, scope and path are part of identity. R1/S7a overlap in cases, not observations. The cross-path union is 42 expectations, not cases or independent trials. DC24 L1 remains an ungated unknown-known-value control. DC39's required-fields keys are ungated; its shared coverage remains essential. Pending-render entries and AS08–AS09's unexecuted expectations add no completed observations.

Design D11/D17 and tasks 7.1–7.5 now retain full initial batch compositions, not just selected cases: complete CSV contexts; DB4/DC16; DB16/DC38/DC39 together. The controlled suite uses declared extractor outputs through deterministic validation/matching/rules without a provider. PDF-origin units preserve the printed citation separately from the injected value. DC38's passing-code mutation is specifically required to fail even when the key is gated; this closes the *planning requirement* for the preparation's disclosed code-verification miss, not the miss by an executed new test.

The 15 v0.1 and 10 v0.2 real-provider paths are retained as proposed 046 extraction-quality and 050 integration handoffs. The rules comparator and four gated keys accompany the handoff. This is sufficient to stop silently narrowing the acceptance plan. It does **not** complete those paths: no local 046/050 task record accepting the handoff exists, and task 1.5 remains unchecked. Confirmation in the receiving plans/tasks is still a dependency; if an owner declines, amend the coverage plan rather than dropping the obligations. 064 remains held-out measurement, not a substitute for development provider coverage. The path table's “Run” entries describe future required work, not recorded runs.

## F2 — CHANGES REQUIRED: integer representation needs a complete invariant

**Locations:** design D7/D9/D17 V1/V5; tasks 2.2/8.2; delta Exact-decimal-arithmetic, Single-permitted-rounding, Unexpected-arithmetic-failure.

**Closed portions.** Context-independent text parsing via direct splitting or `Decimal(text).as_tuple()` avoids normalization/scaling under a rounding context. Input-invalid and missing values remain validation/prerequisite states. Exact integer operations, the explicitly permitted positive-product rounding, plain wire output and separate display ownership address the original blanket-trap defect. The existing execution-state vocabulary is preserved: `execution_state="processing_failed"`, `result=null`; never a fifth result value.

**Remaining gap 1: scale alignment and signs are implicit.** D7 begins with variable `(coefficient, scale)` pairs, then states that the product has scale 7. That follows only after quantity and price have been aligned to scales 3 and 4. The plan does not state that invariant or how sums/differences align operands. The mixed-scale tests cannot supply the missing algorithmic rule. State the target scales or the general exact rescaling rule, signed coefficient construction, and sign-preserving wire formatting. For a pair representing `c × 10^-s`, increasing scale multiplies the integer; decreasing it requires a zero remainder. Sums/differences must first share a scale; product scale is the sum of operand scales. This also covers negative expected totals from discount subtraction and negative price variances when the invoice price is lower than the PO price. Neither becomes an invalid input or an absolute-value metric.

**Signed half-up assessment.** The written `divmod(p, 10**5)` rounding is correct for the supported *positive* quantity-times-price product after scale alignment. It is not a signed half-up algorithm: the same expression maps a signed coefficient `-1250000` at scale 7 to `-12` at scale 2, while half-up would give `-13`. This is not a demonstrated supported-invoice bug, because the only permitted rounding here is on a positive product. Closure can simply restrict that helper to nonnegative expected-line products and reject other uses. If a general signed helper is intended, operate on the magnitude and restore the sign after rounding. Keep signed metrics and totals exact and unrounded; presentation rounding remains outside 048.

**Remaining gap 2: incompatible arithmetic routes.** D7.3 still permits a Decimal implementation alternative, while V5/task 8.2 require rejecting all context arithmetic in `src/rules`. Select the integer route throughout or explicitly scope the permitted dedicated quantize alternative and its static verification. The present checklist would reject an implementation the design calls acceptable.

**Remaining gap 3: failure propagation is not one coherent contract.** D7.4 and the delta say every consuming check *or metric* becomes processing_failed with a null result. Metrics currently have formulas/values, not a defined execution-state/result envelope. Define whether a failed metric is omitted with a processing diagnostic, or has a separate status model; do not invent a metric check result implicitly. Also reconcile this propagation with D8's “proven fail first” rule (F4). A failed derivation cannot supply an exact compared value, but a separate trustworthy price comparison need not be erased merely because its optional variance calculation fails.

**Bounded closure:** specify the representation/alignment/sign/wire invariant, restrict or correctly define signed rounding, choose one arithmetic route, and give the failed-derivation dependency rule including metrics. Add paper examples for `1.2 + 0.003`, a negative variance and a negative derived total, plus a failed optional metric versus a failed required comparison operand. No runtime implementation or test execution is required to close this planning finding.

## F3 — CHANGES REQUIRED: seven demonstrations improve the plan but do not establish complete subjects

**Locations:** design D3–D6, D10; delta Applicability-basis, Typed-findings, Issue-subjects; tasks 1.4/2.1/6.2.

The per-check matrix now enumerates all **14** catalogue checks. It restores applicability records, correction origin, supplier-mismatch operands, duplicate candidate totals/POs, reference conflict cells and affected checks. The input agreement is expressly proposed; semantic differences require reviewing the plan/spec, rather than fabricating information in an adapter. Shared identity now excludes case/request identity and includes snapshot/context/PO line/check/rule; per-case envelopes reference that canonical result. This meets the shared-identity part of the original closure, subject to 039/050 agreeing the import mapping.

| Requested demonstration | Assessment |
| --- | --- |
| Same field error on two lines | Distinct field-line keys now resolve the original collision. |
| Two invoice-scope issues | Case/check/code namespace and header-field qualifier distinguish the illustrated pair. Multiple repeated line numbers still collide as described below. |
| Conflicting receipt | Both rows/cells, null limit and batch finding are retained. |
| Unsupported PO currency | Correct proposed behavior and constructed test; reference-field issue identity remains unspecified. |
| Supplier-mismatched PO | Resolution retains both suppliers and permits the named business failure. |
| Trustworthy empty set | Explicit trust state; no unrelated PO line blocked. |
| Duplicate with different amount/PO | Candidate identity, totals, PO references and history are retained; subject stays stable as candidate content changes. |

Three concrete holes remain:

1. **No PO-line issue subject.** D6's grammar admits invoice, line and field subjects, but no PO-line subject. A multi-line case participating on two PO lines with coverage shortfalls has two issues of the same case/check/code. Neither the shared-result ID nor the scope-content digest is part of the stated issue subject. The original closure required collision-free identities across the complete matrix, not just the seven illustrations. Define a PO-line issue subject and its relationship to the canonical shared result/per-case issue.
2. **Reference and structural multiplicity.** Batch identity `(snapshot, record_kind, reference_key, code)` cannot directly encode the unsupported PO-currency *field* finding illustrated in D6; D5's batch finding rows only specify the two conflict codes. Define reference field paths/categories and their subject namespace. Also, two different repeated line numbers in one invoice map to the same `invoice|repeated_line_number` within `record_structure`. Either declare one aggregate finding containing every repeated key or include the repeated key in the identity; do not lose the second finding. Any row ordinal used for provenance must not pretend an ambiguous logical line became valid.
3. **Repeated-mapping input payload.** D4 offers `repeated_mapping` as an alternative to confirmed/candidate states without specifying the affected mapped PO line, member lines and basis/evidence. Rules need that mapping to retain potential demand on the correct PO line. Add those fields or explicitly retain the underlying supplied link/candidate records with the marker. Likewise make C1/C2 closed-world completeness assumptions inspectable in candidate trust basis, not merely the verified fields used for C3 narrowing.

**Bounded closure:** complete these namespaces and the repeated-mapping payload; demonstrate a case with two PO-line shortfalls, a PO reference-field issue, two repeated line numbers, and a repeated mapping contributing potential demand to its supplied PO line. Keep the 047 agreement proposed until both plans accept it. The pure separate package remains a reasonable compatibility choice; these fixes do not require widening or duplicating the 044 sample.

## F4 — CHANGES REQUIRED: conditional S7b is encoded, but precedence needs a tighter boundary

**Locations:** design D7.4/D8/D13/D14; delta Reason-code-precedence, Conditional-repeated-line-exception, Unexpected-arithmetic-failure.

The original direct omissions are fixed: S7b is now an explicit conditional normative exception in both the local delta and the proposed maintained gate requirement. DC60's conflicting date still produces invoice missing_required_field; DC61's repeated key retains the structure finding and has the separate null-code decision. R1/S7a/S7b remain independent. D9 supplies the metric formulas, accompanying invoice value, comparable-currency/operand requirements, exactly-one-confirmed-participant restriction, failing-coverage shortfall condition and no ceiling excess. T1–T3 are separate proposals.

The new global precedence still needs reconciliation. D8/spec say proven fail first, then processing failure, then S7b; D7/spec say *every* consumer of a failed arithmetic derivation is processing_failed; D14's proposed contract says repeated-key checks are unavailable without stating those earlier exceptions. The governing proven-failure rule preserves a failure established by sufficient trustworthy evidence despite uncertainty elsewhere. It does not license relying on a failed calculation or an ambiguous repeated-line identity as proof.

**Bounded closure:** state that a proven failure requires independently sufficient trustworthy operands, and distinguish that case from failure of an operand needed to establish the result. Apply S7b only at the repeated logical key; preserve independent failures outside that key. Use the same qualification in design, delta and proposed maintenance text. Describe a proven price mismatch with a failed optional variance computation, a required arithmetic operand failure, and a repeated-key line with an apparent discrepancy that cannot be assigned to a unique line. These should yield a single consistent precedence, without a new generic suppression rule.

The new **`exact_arithmetic_failed`** code is explicitly proposed, not current fixture vocabulary. T2 must name its catalogue addition, diagnostic placement/category and propagation policy as part of the owner decision. Existing foundation execution/result fields can represent an incomplete check, but they do not by themselves approve this new code or the treatment of a failed metric. This is a processing-design choice, not a new business exception or implicit contract amendment. Do not hide it under “integer-only” or “the vocabulary already supports this.”

R1 still requires the complete pinned §10.3 replacement and its safeguards, not merely the shortened summary. S7a keeps valid unmatched source text present. S5/G2 remain deferred, and no sealed semantic compatibility is asserted. AS08–AS09 remain unexecuted expectations. No policy is adopted by this assessment.

## F5 — PASS: planned evidence layers and snapshot membership are bounded

D17/task 2.2 now include small carry-transition counts, mixed magnitudes/scales and permutations, discount subtraction/zero/cancellation, a lightweight 100,000-term sum with cost reporting, and the algebraic per-invoice-cap vector. Finite tests are expressly regression evidence; the algorithm's exactness depends on the invariant review. Complete that invariant under F2; the tests are not a substitute for it.

V2 uses contract tables/constructed inputs, separate from V3 authored labels. The preparation evaluator is not imported/copied as the runtime oracle. The comparator rejects duplicate physical/JSON keys before lookup, groups document-plus-record, reports gated values separately and keeps the cause mapping test-only. Keep the “reviewed integer reference” independent of production helpers and use the hand-derived values to avoid a mirrored arithmetic error; this is already the intended layered test design.

D12/task 7.1 exclude DC69 from initial compositions. V4 evaluates a separate AS10-composition frozen context and explicitly claims no AS10/AS15 execution. Its own required-fields/duplicate expectations match manifest §7.4; the complete registry, including rejected detection history, must be frozen explicitly. “DB1 plus DC69” is snapshot construction, not authority to replay prior actions. DB23 demand 60 after DC78 rejection and unchanged DB21 after resolution remain rule-only checks. No provider, authorized rejection, stale-state, import or replay execution is claimed.

## F6 — PASS: one workable delivery route, still pending

D15/tasks 1.1–1.2 now use ancestry for a merge retaining the pin, or a restricted content comparison for a squash. Differences must be separately reviewed, not accepted merely because a squash occurred. The existing task is updated only after integration; until then the local link remains explicitly pending and preparation links remain pinned. No duplicate task/evidence tree is created.

D14 consistently assigns both contract edits and the maintained-spec delta to one separate, owner-authorized maintenance change; 048 carries no duplicate maintained delta. The erroneous task 0.3 reference is fixed. Task/index/backlog remain To Do with a textual 047 block. Group 1 can record planning agreements before 047; runtime groups cannot. Read task 1.3's pre-047 T-decision record as a planning record, with the executable version table created later by 2.3; it must not cause package implementation in Group 1.

The preparation branch still resolves to `9691896671f5c8804639e4663c18f679c59b31dd`; it is not an ancestor of the current origin/main, and the local task record is absent. These are pending prerequisites, not a failed attempt to merge or a reason to duplicate tracking. No merge or branch mutation occurred in this review.

## Exact decisions and agreements remaining

- **R1, fixture owner:** decide S1–S4/S6 known-value/link separation and complete clause replacements, with the reviewed-development-only no-change claim and unverified sealed compatibility.
- **S7a, fixture owner:** independently decide valid unmatched PO -> unavailable/missing_po while raw text stays present.
- **S7b, fixture owner:** independently decide the repeated-key null-code precedence, or retain DC61 L1 as unresolved and reported. Preserve DC60 and independent trustworthy failures.
- **T1, 048 test-design owner:** decide D16 metric emission/formulas and meaningful cause mapping.
- **T2, 048 owner:** decide the completed exact arithmetic invariant, permitted rounding, proposed processing diagnostic and reconciled failure propagation. No new business policy is implied.
- **T3, 048 test-design owner:** decide path-separated strict comparison/gating and initial/changed-snapshot membership.
- **047/048:** jointly agree the completed D4 input contract, including trust assumptions, repeated mapping, resolution evidence and mismatch states; review semantic amendments if needed.
- **046/048/050, with 039 for import:** accept the provider-path coverage handoffs and canonical shared-result/import mapping in the receiving plans/tasks. Until then these remain dependencies.
- **Delivery/maintenance owner:** authorize preparation integration and the single maintenance change through their own workflows; update the existing task link afterward.
- **Replay owner, unassigned:** assign Q1–Q9 execution/scoring before any end-to-end replay acceptance claim. S5/G2 stay deferred.

## Verification and preservation

The original report's content matches the delivered report in this conversation. Its SHA-256 at entry and exit of this re-review is **`fd5664bad57cf2e402c807e61259cbc8f99e64634bc58865b57fa4f62bf521a3`**. No original-report edit was issued. The first review did not retain a prior standalone hash, so this is a comparison with its delivered content plus a before/after hash for this turn, not an invented historical hash attestation.

Reviewed revision-2 SHA-256 values, also checked unchanged after writing this addendum:

| Artifact | SHA-256 |
| --- | --- |
| proposal.md | `7f9a8dfc98afaa2e729a54e724e8963e8ea8058718e3cd7978c83f40bb360fa7` |
| design.md | `beb29fdfc129135a80a06d37a0b5953ebc61b0aa11ce1087115e61f7882fc432` |
| tasks.md | `452e1b4a8fff28416e3b70e028b84bfadc410b9d610726053c7ae249d16782c1` |
| specs/reconciliation-rules/spec.md | `80a0fcd0e7475a1901bddf8a8a9a7c2a64b38c2ca059bfb42186ebb0b3ad07d4` |

Read-only strict OpenSpec validation, backlog render consistency and tracked diff-whitespace checks pass. A small offline review calculation independently enumerated 33/5/4 keys and checked the written divmod formula's positive/signed tie behavior; it imported no project runtime and ran no suite. Current backlog JSON still records 047 and 048 To Do. Relevant project conventions and governing fixture/D16/foundation clauses were reread; no applicable AGENTS.md was found.

Only this new addendum was written. The original report, four artifacts, preparation evidence/branch, runtime, maintained contracts/specs, fixtures, goldens and statuses were preserved. No private material was accessed. No runtime suite, provider call, commit, push, merge, sync, archive, implementation or policy approval occurred.
