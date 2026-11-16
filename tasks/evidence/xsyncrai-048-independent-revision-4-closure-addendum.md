# Independent closure review: revision 4 of xSyncrAI-048

November 16, 2026. Targeted closure of F2 and F4 from the [revision-3 closure addendum](xsyncrai-048-independent-closure-addendum.md), preserving it, the [original planning review](xsyncrai-048-independent-planning-review.md) and the [re-review](xsyncrai-048-independent-rereview-addendum.md).

Reviewed the complete current [proposal](../../openspec/changes/implement-deterministic-reconciliation-rules/proposal.md), [design including D19](../../openspec/changes/implement-deterministic-reconciliation-rules/design.md), [tasks](../../openspec/changes/implement-deterministic-reconciliation-rules/tasks.md) and [spec delta](../../openspec/changes/implement-deterministic-reconciliation-rules/specs/reconciliation-rules/spec.md). Full-file identities are recorded below; the design's older opening “Revision 3” label does not supersede its explicit revision-4 entry and D19.

| Area | Verdict |
| --- | --- |
| F2 — exact domain-scale conversion | **PASS** for planning closure |
| F4 — independent metric dependencies | **PASS** for planning closure |
| Overall planning readiness | **PASS within the stated owner-decision and interface prerequisites** |

No blocking finding remains from this targeted review. This establishes a coherent proposed plan, **not** implementation acceptance, an approved oracle or adoption of policy. **048 remains To Do and implementation remains blocked on 047.** All R1/S7a/S7b and T1–T3 decisions, receiving-owner agreements and execution evidence remain pending.

## F2 — PASS: exact conversion now closes the original counterexample

**Locations:** design D4/D7.1–D7.9/D19; delta Domain-scale-conversion, Exact-decimal-arithmetic, Single-permitted-rounding; tasks 1.3/2.2/8.2.

Revision 3 parsed quantity `40.0000` as `(400000,4)` but described an up-only conversion to scale 3. Leaving it at scale 4 would make a product with a scale-4 price have scale 8, which the rounding helper rejects. Revision 4 expressly selects the other coherent boundary: validated text may be canonical **or not**, redundant zeros are accepted, and `to_domain(text,S)` rescales exactly in either direction. No implicit canonicalization by 046 is assumed.

The independent offline calculation checked coefficients/scales and rational equality, rather than comparing displayed strings:

| Valid text | Direct pair `(c,s)` | Domain pair after conversion |
| --- | --- | --- |
| Quantity `40` | `(40,0)` | `(40000,3)` |
| Quantity `40.0` | `(400,1)` | `(40000,3)` |
| Quantity `40.000` | `(40000,3)` | `(40000,3)` |
| Quantity `40.0000` | `(400000,4)` | `(40000,3)` |
| Price `33.33330` | `(3333330,5)` | `(333333,4)` |
| Maximum quantity `999999999999.99900000` | `(99999999999999900000,8)` | `(999999999999999,3)` |
| Maximum price `999999999999.99990000` | `(99999999999999990000,8)` | `(9999999999999999,4)` |
| Maximum money `9999999999999999.9900` | `(99999999999999999900,4)` | `(999999999999999999,2)` |
| Money `4000.000` | `(4000000,3)` | `(400000,2)` |
| Quantity `0.0010` | `(10,4)` | `(1,3)` |
| Money `-0.0000` | `(0,4)` | `(0,2)`, wire `0` |

Upward conversion multiplies by `10^(S-s)`; downward conversion divides by `10^(s-S)` only with a zero remainder. Both preserve `c × 10^-s`. Every valid value with meaningful precision at most S therefore reaches domain scale S, even with arbitrarily many redundant zeros. Nonzero discarded digits cannot satisfy this invariant and are never rounded away.

Consequently quantity and price always enter multiplication at scales 3 and 4. Actual product/rounding checks included:

- `40.0000 × 33.33330`: `(40000,3) × (333333,4) = (13333320000,7)`; half-up gives `(133333,2)`, wire `1333.33`.
- The two maximum redundant-zero operands above: product `(9999999999999989000000000000001,7)`; expected amount `(99999999999999890000000000,2)`. The exact product is `999999999999998900000000.0000001`. Exceeding stated-money capacity does not invalidate this derived value.
- `0.0010 × 0.00010000`: product `(1,7)`; expected amount `(0,2)`, wire `0`.

I also checked **81** combinations of equivalent quantity 2 and price 3 at lexical scales 0 through 8. Each converts to `(2000,3)` and `(30000,4)`, with product `(60000000,7)`. The rescaling equations establish the general invariant; the finite checks provide additional examples, not a claim of arbitrary-size runtime verification.

### Invalid input and processing failure remain separate paths

The nonzero-remainder counterexamples reproduce exactly:

| Text/domain | Parsed pair | Discard divisor | Remainder |
| --- | --- | --- | --- |
| Quantity `40.0001` / 3 | `(400001,4)` | 10 | 1 |
| Price `33.33335` / 4 | `(3333335,5)` | 10 | 5 |
| Quantity `0.0005` / 3 | `(5,4)` | 10 | 5 |

Their **ordinary input path** is §5.4/046 `excess_precision`, an unknown typed value and completed prerequisite/input handling. They are not ordinary precision processing failures. Exact capacity-bound values such as quantity `1000000000000` are likewise rejected upstream as out_of_range, even though an arbitrary-precision integer could represent them.

The **defensive helper path** is different: if such a value arrives falsely asserted to be validated, it violates the helper precondition. The proposed T2 failure diagnostic handles that contract breach without rounding. Separately, an unexpected failed derivation on genuinely validated inputs produces the proposed processing state only for checks requiring that value. D7.2/D7.9 and the delta distinguish these paths. Task 2.2's direct conversion-failure vectors are precondition tests, not permission to treat normal invalid source inputs as processing_failed. Implementation verification must preserve both paths.

Canonical output removes fractional zeros without changing value or sign: `(-100000000,7) -> "-10"`, `(-1500,2) -> "-15"`, `(1200,0) -> "1200"`, `(1200,3) -> "1.2"`, and zero -> `"0"`. Negative totals and variances remain exact derived values; they are not unsupported negative source amounts. Only the nonnegative scale-7 expected-line product is rounded half up. Metrics/totals are unrounded and display rounding remains elsewhere.

The design, delta and tasks now agree on this boundary. The sharpened static guards cover decimal imports, float conversion/literals and true division; they explicitly remain guards rather than a correctness proof. No runtime suite or production arithmetic code was executed.

## F4 — PASS: each metric now retains its own dependencies

**Locations:** design D7.8/D9/D13/D19; delta Metric-omission and Discrepancy-metrics; tasks 1.3/2.2/6.1.

The dependency graph is now explicit:

| Metric | Own calculation | Eligibility boundary |
| --- | --- | --- |
| price_variance | `(invoice price − PO price) × quantity` | Failing comparable-USD price check and sufficient operands |
| unsupported_quantity_value | `(confirmed demand − limit) × invoice price` | Failing coverage; exactly one participant, confirmed |
| po_line_shortfall | `confirmed demand − limit` | Failing coverage; all participating demand confirmed |
| invoice_value | `quantity × invoice price` | Its derivation succeeds and price_variance or unsupported_quantity_value is actually emitted on that line |

Invoice value shares inputs with other metrics but does **not** depend on the variance formula. Its eligibility does depend on a surviving emitted line metric; the PO-line shortfall alone is not a line companion. The quantity-value and shortfall metrics share the shortfall derivation. No metric determines a check result.

### Original variance-failure example, independently recalculated

For one confirmed participant, quantity **60**, invoice price **105**, PO price **100** and trustworthy receipt limit **50**:

| Injected failed derivation | Emitted exact values | Metric omission records |
| --- | --- | --- |
| None | price_variance 300; unsupported_quantity_value 1050; invoice_value 6300; po_line_shortfall 10 | None |
| Variance only — original counterexample | unsupported_quantity_value **1050**; invoice_value **6300**; po_line_shortfall **10** | price_variance only |
| Invoice value only | price_variance **300**; unsupported_quantity_value **1050**; po_line_shortfall **10** | invoice_value only |
| Shortfall only | price_variance **300**; invoice_value **6300** | unsupported_quantity_value and po_line_shortfall |

These follow from `(105−100)×60=300`, `(60−50)×105=1050`, `60×105=6300`, and `60−50=10`. The price and coverage checks remain completed/fail in all four cases: the injected failures are in optional metric derivations, not their result-determining operands. In the last row, the failed shortfall is not the already valid confirmed demand or limit. These values have different units/overlapping exposure and are never summed.

When variance is the **only eligible primary line metric** and it fails, price_variance gets a computation-failed omission record; no quantity metric survives; invoice_value becomes **not eligible** and gets no metric-omission record. The price check still fails. Revision 3's unconditional removal of invoice value is therefore replaced with the correct actual-companion test.

### Absence has an inspectable cause, never a zero value

D7.8 now separates:

- **Not eligible:** for example, a passing price check produces no variance, or invoice_value has no emitted line companion. No calculation-failure record is invented.
- **Unavailable:** the governing check is unable_to_evaluate or processing_failed. Its prerequisite/processing record explains the missing metric; no metric-calculation failure is invented.
- **Computation failed:** the metric is eligible but its own derivation failed. `metric_omissions` identifies the metric, scope, failed derivation and proposed processing code.

Consumers need the checks, eligibility context and diagnostics together; absence alone is not an encoded zero or a complete explanation. Invoice value's companion state is part of this context. Metrics still have no execution-state/result envelope. No independent completed check is erased by any omission.

Normal successful emissions align with D16 item 7: exact formulas, accompanying invoice value, the single-confirmed-participant condition, one qualifying shared shortfall, and no ceiling-excess metric. The failure exceptions, missing-value interpretations and diagnostic/import behavior are **proposed processing-contract semantics**, requiring T1/T2 and consumer agreement. D13 and task 1.3 now expressly require 043-adapter/039/050 compatibility acceptance; the existing enum is not treated as approval. Whether a future published transport needs changes remains with those owners.

Design, delta and tasks consistently cover both the surviving-quantity example and variance-only failure. No unresolved contradiction remains within this finding's closure scope.

## Accepted findings: limited impact check

- **F1:** the 33 CSV / 5 controlled-PDF / 4 real-provider gated expectations, full contexts, DC38 code regression and path-separated reports are unchanged. Handoffs remain dependencies, not completed coverage.
- **F3:** issue identities, repeated-mapping payload and shared-result namespaces are unchanged. D4 now makes the numeric input boundary explicit, consistently with F2; the 046/047/048 agreement remains proposed.
- **F5:** the added conversion and metric examples strengthen planned verification without claiming executed replays/providers. DC69 membership is unchanged; finite examples and import bans remain distinct from invariant review.
- **F6:** preparation integration, squash-equivalence verification, pending task link, separate maintenance change and To Do tracking remain unchanged.

## Exact approvals still required

1. **Fixture-contract owner — R1:** decide S1–S4/S6 on the complete replacement and related clauses, preserving reviewed-development-only no-change and unverified sealed compatibility.
2. **Fixture-contract owner — S7a:** independently decide valid unmatched PO -> unavailable/missing_po without changing raw presence.
3. **Fixture-contract owner — S7b:** independently decide the narrow repeated-key null-code exception, preserving DC60 and independent results; otherwise retain the unresolved key visibly.
4. **048/test-design owner — T1:** adopt or amend D16 formulas/emission, actual-companion invoice_value eligibility and meaningful cause mapping.
5. **048/processing-contract owner — T2:** adopt or amend exact up/down conversion, signed arithmetic/wire form, nonnegative line rounding, exact_arithmetic_failed, derivation propagation, participant failure projection and per-metric absence/omission semantics. Approval must include the adapter/import compatibility agreement.
6. **048/test-design owner — T3:** adopt or amend strict path-separated comparison/gating and snapshot membership.
7. **046/047/048:** agree validated numeric text versus unknown classifications/raw evidence, reference resolution, repeated mapping and C1/C2/C3 trust basis. **039/050/043-adapter owners:** accept canonical shared identity, issue namespaces, diagnostics, absent derived values and metric-omission import behavior.
8. **046/048/050 and receiving owners:** accept provider-path handoffs in their own plans/tasks; 064 retains held-out measurement. The replay owner remains unassigned until Q1–Q9 execution/scoring is authorized and owned.
9. **Delivery/maintenance owner:** separately authorize preparation integration and the single contract-maintenance change, then update the existing task link. This review performs neither action. S5/G2 remain deferred.

Final oracle acceptance additionally requires the maintained changes, a non-provisional rule version and executed scoped verification. Planning PASS supplies none of those approvals or runtime evidence and does not authorize implementation before 047 is delivered.

## Reviewed identities, checks and preservation

Branch: `docs/xsyncrai-048-rules-plan`; HEAD `4d2f2b2b72830afae7c0efbf83836aa986c30c05`. Preparation branch remains `9691896671f5c8804639e4663c18f679c59b31dd`. All three prior reports and all four current artifacts were hashed in full before and after this review. D19 is covered by the entire design hash.

| File | SHA-256 |
| --- | --- |
| Original planning review | `fd5664bad57cf2e402c807e61259cbc8f99e64634bc58865b57fa4f62bf521a3` |
| Re-review addendum | `c4ef5122a5bb3907b6719c92c985ecb464395fdb8259becb01b16ed1f981acca` |
| Revision-3 closure addendum | `8a15d402c6a9447311da785f6fffc46ba3ed0d517a3e9a7722d5b46ec54bdb32` |
| proposal.md | `90b8644d3cdf74b31b21527a446ec5f9f3475ba726e5911c607d052d3010b35d` |
| design.md, including D19 | `f0c832b44e2971e265b08bf4d8462ee786c502fb5e8dbfc03f6916a8ed2ab29d` |
| tasks.md | `5cbe2f18ea2e47a3a082dab9e740ff8952f36f467067fdbacbc7ea51cde10114` |
| specs/reconciliation-rules/spec.md | `36f7b501cd928fbf106fc82a5c911055dd268a76ea55367acf3529f9cac08f02` |

The original and re-review hashes match their retained identities. The prior closure report was reread and pinned here, with before/after preservation; this does not invent a historical hash attestation. The artifacts remain untracked, so their full hashes, not a tracked-only diff, identify the reviewed candidate.

Strict OpenSpec validation, backlog render consistency and tracked whitespace checks passed. Offline reviewer arithmetic used standard-library integer/rational calculations only, with no project imports, generation or runtime suites. These calculations verify the written plan's examples and invariants, not delivered runtime behavior. Report links/whitespace and 047/048 To Do statuses were checked.

Only this new addendum was written. All reviewed artifacts/reports, preparation evidence/branch, runtime, maintained contracts/specs, fixtures, goldens and statuses were preserved. No private material was accessed. No implementation, fix, policy approval, runtime suite, commit, push, merge, sync or archive occurred.
