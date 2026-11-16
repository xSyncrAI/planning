# Independent closure review: revision 3 of xSyncrAI-048

November 16, 2026. This supplements and preserves the [original planning review](xsyncrai-048-independent-planning-review.md) and [targeted re-review](xsyncrai-048-independent-rereview-addendum.md). Reviewed the complete revision-3 [proposal](../../openspec/changes/implement-deterministic-reconciliation-rules/proposal.md), [design, including D18](../../openspec/changes/implement-deterministic-reconciliation-rules/design.md), [tasks](../../openspec/changes/implement-deterministic-reconciliation-rules/tasks.md) and [spec delta](../../openspec/changes/implement-deterministic-reconciliation-rules/specs/reconciliation-rules/spec.md).

**Overall planning readiness: CHANGES REQUIRED.** F3's remaining planning defects are closed. F2 and F4 retain the bounded defects below. This is a review of proposed behavior, not implementation acceptance or policy approval. **048 remains To Do and implementation remains blocked on 047.**

| Finding | Verdict | Reason |
| --- | --- | --- |
| F2 — arithmetic | **CHANGES REQUIRED** | The core signed arithmetic and positive rounding are coherent, but the input-to-domain-scale invariant excludes accepted redundant-zero representations without declaring a canonical-input boundary. |
| F3 — interfaces and identity | **PASS** | The four demonstrations, repeated-mapping payload, typed namespaces and delimiter construction address the previous counterexamples. Agreements remain pending. |
| F4 — precedence and processing semantics | **CHANGES REQUIRED** | Per-check precedence addresses the original paper cases, but unconditional omission of accompanying invoice value conflicts with a surviving quantity metric; the new processing semantics still require owner/consumer acceptance. |

F1/F5/F6 retain their previous bounded PASS verdicts except for the arithmetic/metric interactions explicitly identified here. No unrelated accepted scope is reopened.

## F2 — arithmetic: closed portions and remaining criterion

**Locations:** design D7.1–D7.9 and D18 F2; tasks 2.2/8.2; delta Exact-decimal-arithmetic, Single-permitted-rounding, Metric-omission.

The signed representation `(c,s) = c × 10^-s`, direct text parsing and exact integer arithmetic now provide an actual algorithmic basis. Rescaling up preserves value; downscaling is exact only with a zero remainder. Because downscaling requires divisibility, Python's floor division also gives the correct signed quotient for a negative coefficient. Alignment to the larger scale preserves sums, differences and comparisons; products multiply coefficients and add scales. `1.2 + 0.003 = 1.203`, `(95-100) × 2 = -10`, and `10-25 = -15` follow exactly. Negative derived values are not negative source-input violations and are not converted to absolute values.

Canonical wire serialization preserves signs, removes only fractional zeros, emits no exponent and maps zero to `0`. For scale zero the point is at the end and is removed; integer trailing zeros must remain. Examples implied by the recipe are `(1200,0) -> "1200"`, `(1200,3) -> "1.2"`, `(-3,3) -> "-0.003"`, and `(0,7) -> "0"`. The foundation's `canonical_decimal`/`DerivedDecimal` semantics support this form. Serialization is not display rounding.

### The nonnegative scale-7 helper works after correct conversion

For a quantity represented at scale `s_q <= 3`, upscaling gives `Q = c_q × 10^(3-s_q)`. For a price at `s_p <= 4`, `P = c_p × 10^(4-s_p)`. Their product `(Q×P,7)` represents exactly the original product. Then division by `10^5` gives cents: quotient plus one when twice the nonnegative remainder is at least `10^5` is precisely half-up rounding.

An offline reviewer calculation exercised all **20** scale-position combinations (`s_q=0..3`, `s_p=0..4`) with equivalent values for quantity 2 and price 3. All reach the helper at scale 7 and yield 6. This is finite regression evidence; the algebra above establishes the conversion for all such coefficients. Fewer fractional digits are therefore handled correctly. The half-cent example similarly uses `2.5 -> (2500,3)` and `0.0500 -> (500,4)`, yielding `(1250000,7) -> (13,2)`.

The previous negative-tie counterexample is now properly excluded from this helper. Valid supported quantity/price inputs are positive; negative totals and variances never use it. Rounding belongs only to expected line amounts. Display rounding remains with 049/058.

### Remaining F2 defect: “never down” does not cover the declared valid inputs

D7.1 preserves the lexical fractional length in `s`. D7.2 then says validated inputs are rescaled **up** to their domain scales and “never need rescaling down.” That statement is false for the accepted redundant-zero representations unless 046 is explicitly required to supply already canonical typed values. That input requirement is not stated in D4/the delta; the delta itself includes the redundant-zero maxima as a no-failure scenario.

| Accepted value | Direct parse | Domain scale | Required exact conversion |
| --- | --- | --- | --- |
| Quantity `40.0000` | `(400000,4)` | 3 | Down by 1, remainder 0 -> `(40000,3)` |
| Price `33.33330` | `(3333330,5)` | 4 | Down by 1, remainder 0 -> `(333333,4)` |
| Quantity `999999999999.99900000` | Scale 8 | 3 | Down by 5, remainder 0 |

Contract §5.2 explicitly accepts these by value. Following only the stated upscaling route leaves an over-scale product, which the scale-7 helper rejects as a processing error. D7 already defines the exact downscale operation, but never connects it to this valid-input path. This is a planning contradiction, not a claim that an implemented engine has failed.

**Bounded closure:** choose and state one consistent boundary in design/spec/tasks and the proposed 046/047 input agreement:

- Accept validated plain-decimal representations and exact-rescale both up **and down** to scales 3/4/2, accepting redundant zeros and rejecting only nonzero discarded digits; or
- Require canonical typed values from 046, keep raw text separately, and explicitly test that raw redundant-zero inputs pass through that canonicalization before entering the helper.

Include the three vectors above and equivalent fewer-digit representations. No new input rounding or policy exception is needed.

### Failure separation is substantially repaired

D7 now distinguishes failed derivations (no value plus diagnostic), checks needing those derivations (processing_failed/null result/null category), and optional metrics (omitted with diagnostics). Independent checks keep their results. A failed expected-line-amount derivation affects line arithmetic, not a price comparison or receipt demand based on otherwise valid quantities. A failed optional variance does not erase the price failure. Participant projections of a processing-failed shared check use execution state plus null result, not a fifth business result.

The remaining multi-metric omission interaction is assessed under F4 below.

### Import bans are guards, not arithmetic evidence

The single integer route removes the former conflict between permitted Decimal quantization and static bans. Nevertheless, banning a `decimal` import alone cannot enforce the route: Python `1 / 10` produces a float with no import. The “no float use” check must cover arithmetic operators/conversions and indirect helper use, while the invariant review verifies parsing, rescaling, alignment, wire output and rounding. D17 already distinguishes finite examples from the invariant review. Neither the 100,000-term test nor import checks prove arbitrary-size correctness. No runtime or static implementation suite was run here.

## F3 — PASS: interfaces and issue-key construction

**Locations:** design D4–D6 and D18 F3; delta Applicability-basis, Typed-findings, Issue-subjects, Shared-PO-line-observations; tasks 1.4/4.2/6.2.

The four requested additions now resolve the previous counterexamples:

1. One case short on two PO lines has distinct `po_line:PO-7:1|receipt_coverage_shortfall` and `po_line:PO-7:2|receipt_coverage_shortfall` subjects. Each payload references its own canonical shared result and participant lines. This does not multiply the physical shared result.
2. `ref:po:PO-9:currency|unsupported_currency` is now a reference-field finding with a typed raw/classification payload, affected lines/cases and blocked comparisons. Reference conflicts retain all conflicting cells, rather than becoming a digest alone.
3. Rows numbered 1,1,2,2 produce distinct `invoice|repeated_line_number|1` and `...|2` findings. Logical line 1 and logical line 2 each remain one ambiguous key with all rows cited; row ordinals no longer invent usable logical identities.
4. `repeated_mapping` retains the supplied mapped PO line, all member lines, source citations, PO-link dependency and unchanged underlying links/candidates. D4-a can therefore place confirmed demand 15 plus potential demand 40 on that supplied PO line, compare 55 with 60, and keep the repeated members' own coverage unavailable. Rules do not perform matching to reconstruct it.

### Encoding assessment, not just a textual collision assertion

I separately exercised **5,694** offline encode/decode and collision checks for the new PO-line and reference subject forms. Inputs included every permitted single-character business identifier (`A–Z`, `a–z`, digits, `_ . / -`), identifiers containing each permitted punctuation mark, reserved-looking words, 256-character identifiers, and line numbers 1/2/2147483647. The reference cases covered supplier/PO/PO-line/receipt-line namespaces, aggregate versus field findings and multiple codes. No collision or failed round trip occurred.

The stronger basis is the grammar, not that finite count:

- Business IDs cannot contain `:` or `|`. In particular, `/` is valid and remains inside an ID; it is **not** the separator used by this grammar.
- `|` separates the closed code/qualifier suffix. Prefix tags distinguish invoice, line, PO-line and field scopes.
- A PO-line scope has an ID followed by one positive integer. For reference findings, record kind determines whether the logical key has one component or two. The optional field is a closed field name, not an arbitrary identifier suffix. Serialization/validation must enforce these typed alternatives rather than admit arbitrary colon-delimited strings.
- Opaque document/source-record keys may contain delimiters but are excluded from these subjects. They remain citation/provenance locators; importing one into the subject grammar would violate its boundary.

Case issue identity remains `(case, check_type, subject_key)`, so same text in two cases or check types does not merge issues. Batch finding identity is the explicit outer `(snapshot, encoded finding)` tuple; identical source keys in different snapshots remain distinct. Shared result identity includes snapshot, context version, PO-line identity, check type and rule version, independent of case request. Stable issue subjects intentionally do not change on every request/version; observation metadata and inspectable scope content carry the changed context/version and evidence. Consumer import must preserve these outer namespaces and version metadata, rather than deduplicating on subject text alone.

This PASS covers the intended typed logical key construction and the four new demonstrations, not a runtime serializer, database importer or universal hash-collision proof. C1/C2 remain declared closed-world fixture assumptions; C3's narrowing references are inspectable. 047/048 agreement and 039/050 acceptance of shared-result/issue mapping remain explicitly pending. A label or this review cannot confirm those agreements.

## F4 — CHANGES REQUIRED: precedence examples close; multi-metric omission does not

**Locations:** design D7.8/paper examples, D8–D10, D13–D14 and D18 F4; delta Result-and-reason-code-precedence, Metric-omission, Discrepancy-metrics.

### Original paper cases: now coherent per check and scope

| Counterexample | Revision-3 assessment |
| --- | --- |
| Valid `95` versus `100` price failure; only optional variance derivation fails | Price check remains completed/fail with both prices. Variance omission does not turn the check into processing_failed. |
| Expected line amount fails, while valid prices independently disagree | Line arithmetic is processing_failed/null; the separate price check remains fail. Coverage does not depend on expected line amount and retains its own result when its demand inputs are valid. |
| Repeated logical line 1 has an apparent arithmetic discrepancy; unique line 2 has a valid price mismatch | No row is chosen as logical line 1. Its dependent checks and invoice total are unavailable; unique line 2 retains its price failure. Raw structure detection still records repeated_line_number at invoice scope. |
| DC60 header-date conflict with unique line keys | Invoice required-fields retains missing_required_field, line required-fields passes; S7b does not become a blanket structural null-code exception. |

D8 and the delta now place failed result-determining derivations and repeated-key ambiguity before any claim of proof, with independent scopes retained. D14's proposed S7b text includes dependent operands and independent-result preservation. Its fixture unavailable/null-code rule concerns usable completed observations; the proposed processing branch separately governs inability to complete. This does not authorize manufacturing a result from failed arithmetic or an ambiguous row. R1's complete PR1 replacement is now quoted with the §5.4/compatibility/§14.5 safeguards intact.

### Remaining counterexample: failed variance alongside a successful quantity metric

The metric-omission scenario unconditionally says a failed price variance causes **both** price_variance and its accompanying invoice_value to be omitted. D7's paper example says the same. That is only valid when no other emitted metric on the line requires invoice_value. It is not a general dependency rule: invoice_value's formula does not depend on price_variance.

Take one confirmed line with quantity **60**, invoice price **105**, PO price **100**, and a trustworthy receipt limit **50**, with exactly one participant. Both comparisons are valid failures. The ordinary exact figures are:

- price variance: `(105 − 100) × 60 = 300`;
- unsupported quantity value: `(60 − 50) × 105 = 1050`;
- invoice value: `60 × 105 = 6300`.

Inject a failure **only** into the variance derivation. The price and coverage checks stay fail; unsupported_quantity_value still emits 1050; invoice_value is still derivable as 6300 and accompanies that quantity metric under D16 item 7/T1. The current unconditional scenario instead omits invoice_value. It conflicts with the intended accompanying-value convention and D7.8's own rule that only dependent formulas are omitted. A valid optional-metric failure is being allowed to suppress a different surviving metric's companion value.

**Bounded closure:** make omission conditional on actual dependencies and remaining emission eligibility. Retain invoice_value whenever another emitted line metric requires it and its own derivation succeeded. Omit it when its own derivation failed or when no remaining emitted metric makes it eligible. Add the counterexample above, plus the simpler case where variance is the only eligible metric and both it and its otherwise ineligible companion are omitted. Apply the qualification consistently to design, delta and planned tests. Do not sum the surviving exposures or change either proven check result.

### New processing semantics still need approval and compatibility review

D10/D13/tasks 1.3 now expressly propose `exact_arithmetic_failed`, null issue category, derivation-failure propagation and metric-omission diagnostics under T2. This addresses the previous failure to name the decision. It does **not** establish semantic compatibility merely by calling the addition “processing design” or “not a contract amendment.”

The existing foundation permits processing_failed/null result and an extensible failure-code string. That supports the basic projection syntactically. It neither defines the new diagnostics nor accepts their propagation/omission semantics. The closed 044 sample result has no such diagnostic collections and is deliberately preserved; compatibility must be assessed at the new local result/043 logical adapter and 039/050 consumer boundaries. Required evidence includes rejection of processing failures as business results/issues, retention of independent failed checks, omitted metrics distinguished from zero, resolvable failure diagnostic references and explicit handling of absent derived values.

T2 must be adopted or amended by its owner, with the relevant contract/adapter/import owners accepting the mapping before implementation/final acceptance. This review does not decide whether a future released transport change is required. “Not business policy” is not evidence that no processing-contract change is needed. R1, S7a, S7b and T1–T3 remain separate decisions; none is approved here.

## Limited recheck of F1/F5/F6

- **F1:** D11/tasks 7.x retain the accepted 33 CSV / 5 controlled-PDF / 4 real-provider inventory, full contexts, DC38 passing-code mutation and separate controlled/provider reporting. No newly changed identity adds or removes one of those scoped check keys. Provider handoffs remain dependencies, not completed coverage.
- **F5:** the new arithmetic paper examples and invalid-helper-input tests strengthen the planned boundary tests. The zero-representation path identified under F2 must also be coherent. Finite tests still do not prove arbitrary-size exactness; labels remain comparator-only. Initial composition/DC69 handling and the absence of executed-replay/provider claims are unchanged.
- **F6:** preparation integration, ancestry or separately reviewed squash equivalence, pending local task link and one separate maintenance change remain the accepted route. Task 1.3 now explicitly records pre-047 T decisions in planning records, with the executable table deferred to 2.3. No work was performed along that route.

## Exact approvals and agreements still required

1. **Fixture-contract owner — R1:** decide S1–S4/S6 on the full §10.3 replacement and related clauses; retain the reviewed-development-only no-change statement and unverified sealed semantic compatibility.
2. **Fixture-contract owner — S7a:** separately decide valid unmatched PO -> unavailable/missing_po without changing raw presence.
3. **Fixture-contract owner — S7b:** separately decide narrow repeated-key null-code precedence, preserving DC60 and independent trustworthy results; otherwise keep DC61 L1 unresolved and reported.
4. **048/test-design owner — T1:** decide D16 metric formulas/emission and meaningful cause mapping, including the corrected multi-metric companion rule.
5. **048/processing-contract owner — T2:** decide the completed conversion invariant, nonnegative-only rounding, exact_arithmetic_failed placement/category, failed derivations, participant failure projections and conditional metric omission. Obtain adapter/import compatibility acceptance; do not infer it from the existing enum.
6. **048/test-design owner — T3:** decide path-separated comparison/gating and initial/changed-snapshot membership.
7. **047/048, with upstream 046:** jointly agree the actual typed/canonical field boundary, reference resolution, repeated mapping, trust states and C1/C2/C3 basis. D4 remains proposed until recorded on both sides.
8. **039/050 and 048:** accept shared physical identity, per-case issue handles, version/snapshot namespaces and processing-diagnostic/omission import behavior. **046/048/050** must accept the real-provider handoffs; **064** retains held-out measurement.
9. **Delivery/maintenance owner:** separately authorize preparation integration and the single contract-maintenance change, then update the existing task link. The unassigned replay owner still needs to own Q1–Q9 before end-to-end replay claims. S5/G2 remain deferred.

## Full reviewed hashes and preservation

Branch HEAD is `4d2f2b2b72830afae7c0efbf83836aa986c30c05`; the preparation branch remains `9691896671f5c8804639e4663c18f679c59b31dd`. The four revision-3 artifacts are untracked, so the tracked diff alone is not the reviewed candidate. D18 is part of the complete design hash below, not a separately hashed excerpt.

| Reviewed file | SHA-256 |
| --- | --- |
| Original planning review | `fd5664bad57cf2e402c807e61259cbc8f99e64634bc58865b57fa4f62bf521a3` |
| Re-review addendum | `c4ef5122a5bb3907b6719c92c985ecb464395fdb8259becb01b16ed1f981acca` |
| proposal.md | `bb3f820932a71ab81bb0c803fe068b75eb3d42045aac48009e9ce5d1a95d0387` |
| design.md, including D18 | `5b926c2a8f5b0ae1a5e2e83bb6449e818bce410da0fd25b3225571453d3eb5e4` |
| tasks.md | `5932cd00abb7eaa6c5be549c93a9824400fab3fb17ce3ee9f502bfa43d62f6e8` |
| specs/reconciliation-rules/spec.md | `19fdbf259338b5ac97e1d512f7b76bd413b4f7fb3307fd37368183ec70688a8a` |

All six full-file hashes were checked before and after this closure review. The original report matches its previously retained hash. The re-review was reread against its delivered content and its hash is retained here; this does not invent a pre-existing historical hash record. Neither report was edited.

Strict OpenSpec validation, backlog render consistency and tracked whitespace checks passed. Offline reviewer calculations used only standard-library arithmetic/string operations; no project runtime or suite was imported/executed. Local report links and whitespace were checked. Backlog JSON still records 047/048 To Do. Applicable project guidance and the relevant fixture, foundation and D16 boundaries remain the governing sources.

Only this new closure addendum was written. Artifacts, both prior reports, preparation evidence/branch, maintained contracts/specs, runtime, fixtures, goldens and statuses were preserved. No private material, runtime suites, implementation, fix, commit, push, merge, sync or archive was involved.
