# Independent targeted re-review — xSyncrAI-048 preparation

November 7, 2026. This addendum preserves and supplements [the original independent review](independent-review.md). It reviews preparation, not implemented reconciliation. **048 remains To Do and implementation remains blocked on 047.**

| Requested verdict | Verdict |
| --- | --- |
| **A. Original validator findings and newly demonstrated gaps** | **PASS for the four original demonstrated fixes. CHANGES REQUIRED for two newly reproduced gaps in selected-case operand/identity validation (F1–F2).** The original 33 regression tests are meaningful but not complete coverage. |
| **B. Acceptance-pack readiness** | **CHANGES REQUIRED before approval as a verified acceptance-preparation pack.** The cross-path R1 inventory is substantively corrected; original selected expectations remain usable for discussion. Close F1–F2 and qualify F3–F4. This does not require runtime rules or executed replays. |
| **C. PR1 recommendation and owner decisions** | **CHANGES REQUIRED to the recommendation as currently framed.** The known-value/link separation is a reasonable owner-review direction, not an independently approved contract reading. S5 and S7 need separate decisions and narrower wording; byte preservation cannot establish sealed-oracle compatibility. |

## 1. Preservation, authorship and exact reviewed identity

Branch `docs/xsyncrai-048-acceptance-prep`; HEAD, `origin/main` and merge base: **`61f121681515a22367ffdc2315478bcad298cb1f`**. The index is empty and there is no committed branch delta. The tracked working-tree diff is exactly one new To Do row for 048 in `tasks/README.md`. Before this re-review, the seven files under the evidence directory listed below and `tasks/xSyncrAI-048.md` were untracked. Their full contents, not merely the tracked `git diff`, constitute the reviewed preparation. The retained revision-2 validator supplies the exact old code for the implementation comparison.

**Interrupted-turn audit:** I issued no repository implementation or documentation writes in the interrupted turn. The only explicit write was `/private/tmp/xs048_original_review_tests.py`, extracted verbatim from Appendix A. Commands ran the current validator and mutation suite without `--write-report`, and disposable development generation. I had announced possible fixes, but the turn ended before any patch, source copy or implementation-write command. The revised validator, 33 regressions, reports and R1 text were already present at the first inspection. Their byte sizes and modification times were unchanged at this turn's first inspection; the same 5564-assertion baseline and 33-regression results reproduced.

There was no complete pre-interruption hash snapshot of those revised files, so this is an audit of my issued commands plus retained metadata/output, not proof that no other actor could have written concurrently. I do not attribute the pre-existing dirty tree to myself. The original report and revision-2 baseline do have retained digest guards. No implementation authored by me needs exclusion from approval, and no existing coding-agent work was reset, reverted or overwritten.

Reviewed SHA-256 values (also retained in [reviewed-files.json](rereview-evidence/reviewed-files.json)):

| File | SHA-256 |
| --- | --- |
| `tasks/README.md` | `dbdcaa0328b23e16d0da308dcfae969db5f8446dc6bf03a749b7bd376f81db07` |
| `tasks/xSyncrAI-048.md` | `13adcef7819dc8ab34c193ad07691c76a7f2d7bba49a6ea02c4055726a64e5bb` |
| `baseline/validate_preparation.r2.py` | `b35233c34364d73e0f22ad7a0afee69d14233d27a76e11e730630f045c6c134f` |
| `business-acceptance-preparation.md` | `83ae1386b05ae049af8af4854c5bfeec156b1794788554721d45a66378aff8a2` |
| `independent-review.md` | `3390a55b325056cbffcd716e78284a5a6b65bde725d5864c4f11630d8f34364e` |
| `mutation-regression-report.md` | `9af73c0b1de83510c60d9bd941feed37572fd34d3db2af4e766c0f97832ad746` |
| `mutation_regressions.py` | `0d77f4c3b4090c8b11da3ed08ce3c06d87268e2f8e18301c2f6660b571c7d550` |
| `validate_preparation.py` | `bc12b25dc53044ce1428c13e11801d91acdb74e2f1a33dfb8490a1db8fca809c` |
| `validation-report.md` | `9c7a02114fb7efc8c47b966cba6ae00451a1c1f2ce577287e548f1f49494083e` |

Paths without a `tasks/` prefix are relative to this evidence directory. The baseline digest equals the validator digest recorded in the original independent review. Appendix A was extracted and run **without changing its code**, against each version in a disposable shim checkout. The original report, baseline and original tests remain unchanged.

Project instructions read: root README, task-index conventions, `openspec/config.yaml` and [shared project conventions](../../../skills/xsyncrai-project-context/references/spec-driven-development.md); no applicable AGENTS.md was found. Governing evidence includes contract v0.1 §§5–7, 10–16 and 19; both public manifests; D16; the authored source/templates relevant to the revised inventory; schema numeric capacities; and public sealing/preservation source only. No private root, held-out labels or commitment record was opened.

## 2. Blocking findings, reproduction and bounded closure

### F1 — P2: unknown receipt limit bypasses potential-demand operand validation

**Location:** `validate_preparation.py:1034`, `compare_batch`, especially the `limit is None` branch at line 1068; pack §11's strict demand/operand coverage claim.

**Reproduction:** On a freshly generated and golden-verified disposable v0.1 copy, edit `evaluation/batches/DB14.json`, `po_lines.P35/1.receipt_coverage.compared.potential_demand.exact`, from `0` to `999`. Separately remove that operand altogether. Run `compare_selected` with fresh Dataset instances. Both probes are retained in [probes.py](rereview-evidence/probes.py); [results.json](rereview-evidence/results.json), `new_adjacent_probes`, records both runs.

**Expected:** reject a false or missing potential-demand operand. DC35 has confirmed demand 30 and potential demand 0. Its receipt-key conflict makes the *limit* untrustworthy; it does not make known demand operands arbitrary.

**Observed:** **zero failures** for both mutations. With a null limit, the comparison checks null limit and confirmed demand but bypasses `compare_operands`, leaving potential demand and the complete operand inventory unchecked.

**Effect:** scenario 8's result remains `unable_to_evaluate`, so this is not a demonstrated false clearance. It is a selected-case exact-compared-value defect: the validator accepts an invented 999 potential quantity or omission of a known zero while claiming strict operand verification. Golden byte checking would detect the changed file but would not close the independent semantic-check gap.

**Bounded closure:** compare the expected operand keys and all known values even when the limit is null; retain the null representation and unavailable result. Add these two focused regressions. No new business rule, fixture or runtime engine is needed.

### F2 — P2: duplicate physical PO-line identities can hide a contradictory result

**Location:** `validate_preparation.py:1039`, the `by_key` dictionary comprehension, and subsequent inventory/participation validation; pack §11's complete PO-line and participant coverage claims.

**Reproduction:** In disposable v0.2 `evaluation/batches/DB23.json`, insert a first `po_lines` entry named `REVIEW_ALIAS`, copied from `P76/1` with the **same** `po_line_key`, but coverage changed to pass (code/category null) and participants emptied. Leave the original correct `P76/1` entry last. Run `compare_selected`. See `new_adjacent_probes` in retained results.

**Expected:** reject two authored entries representing the same physical PO-line/check identity, including the hidden pass and missing participants. Contract §19.3 keys the shared observation by snapshot, PO-line key and check, not the catalogue dictionary alias.

**Observed:** **zero failures**. Dictionary construction silently overwrites the first entry with the last. Comparing sets of the resulting keys cannot detect this duplication, and only the surviving entry is inspected.

**Effect:** scenario 6's original 90/80/100 result remains correctly derived, and the original missing-participant mutation is fixed. However, the checker can accept contradictory pass/fail representations and incomplete participation for that same selected shared result. A consumer traversing all entries could count or display both. This is a validation-identity gap, not proof that any runtime consumer does so.

**Bounded closure:** enforce uniqueness before reducing entries to a lookup, then validate all admitted entries. Retain a duplicate-identity regression with different values and test either insertion order. Do not change PO-line business semantics or require runtime execution.

### F3 — P2: PR1 bundles an untested link-state rule and overbroad structural exception

**Location:** `business-acceptance-preparation.md:375` (S5), line 377 (S7), replacement §10.3 at line 397, and the invalid-identifier effect row at line 410.

**Reproduction by clause comparison:** compare S5's unconditional “link check unavailable” / gate unmet against contract §7.4 and §10.2: supplier identity can be established by reviewer confirmation, and the PO-line check permits `po_line_number` **or trustworthy candidates**. Compare S7's “Where `record_structure` fails on a line key, that key's checks … [have] no reason code” against the narrower DC61 repeated-line-number label/template and D16 item 5. No new fixture is created for this review.

**Expected:** a recommendation that resolves R1's check ownership without silently prescribing all link outcomes for malformed identifiers, or converting one authored repeated-line example into a blanket suppression of reason codes. Each adopted convention or new implication should have an explicit owner decision.

**Observed:** the proposal recognizes S5 has no fixture but nevertheless gives it an unconditional check/gate outcome. An invalid source field is unknown under §5.4 and its input issue stays open; that alone does not exhaust the independent confirmation/candidate routes for every kind of link. In a context with sufficient independent link evidence, the open input finding can still block clearance under §14.5 without proving the gate itself unmet. S7 similarly generalizes beyond the demonstrated repeated-line-number case and is placed next to a generic unknown-value reason-code rule without a tightly scoped precedence statement.

**Effect:** neither problem changes an existing selected initial outcome. They affect approval of PR1 as a coherent, bounded semantic resolution. Reproducing existing labels is insufficient evidence for these generalizations.

**Bounded closure:** separate the ownership decision from S5's blanket link-state assertion. Keep §5.4 findings and §10.2/§14.6 link establishment authoritative; state what is untested. Split S7 into the unmatched-PO convention and the DC61 repeated-line-key convention, scope the latter to the demonstrated condition, preserve input findings and proven failures, and state reason-code precedence explicitly. The owner may then choose whether to adopt those conventions with R1 or as separately reviewed follow-ups. This review does not require implementing invalid-ID rules or modifying frozen fixtures.

### F4 — P2: absence of a contract hash is not proof of no semantic effect on sealed evidence

**Location:** pack §5.1 “What PR1 leaves alone,” line 415; validator's `frozen_sources` substring assertions at lines 1704–1712.

**Reproduction by public-source inspection:** `synthetic/heldout/seal.py:320` records hashes for templates, manifest and catalogues, along with sealed files. The public preservation test lists specific frozen files/trees. The validator only checks that selected public Python files do not contain the literal `xSyncrAI-Fixture-Contract` substring.

**Expected:** distinguish unchanged bytes from compatibility of their meanings with a changed governing contract. Public source inspection can support a statement about direct digest dependencies, without asserting the answer labels in an unseen sealed cohort conform to revised semantics.

**Observed:** the prose connects “no … sealed record” / “0 changes” to the absence of a contract pin; the assertion's failure message treats that search as a test of whether contract edits are “free of frozen effects.” This is stronger than the evidence. A contract can change the interpretation of unchanged labels without changing their bytes or a seal digest.

**Effect:** no present byte change or need to reseal is demonstrated, and the public tooling does not directly hash this contract in the inspected digest block. The unsupported certainty concerns future PR1 semantic compatibility, not a claim that the current sealed record is corrupt.

**Bounded closure:** retain the factual byte-preservation/direct-dependency statement, but explicitly leave sealed-oracle semantic compatibility unverified and remove any inference that the substring check proves it. Owner review can record the limitation without private inspection or resealing in this task.

## 3. Original fixes: independently exercised and accepted

The original unchanged Appendix A produced:

| Probe | Exact retained baseline | Revised validator |
| --- | --- | --- |
| Clean comparison | No failures | No failures |
| Filled DC87 PO | Detected | Detected |
| Shared DB23 demand change | Detected | Detected |
| Wrong coverage code | Missed | Detected for wrong code |
| Wrong ceiling limit | Missed | Detected for wrong operand |
| Wrong price operand | Missed | Detected for wrong operand |
| Missing participant | Missed | Detected for participant-set mismatch |

The retained 33 cases comprise 9 code/state/inventory mutations, 13 operand/metric/candidate mutations and 11 participation/PO-inventory mutations. I inspected the edits and reran all 33 against both versions; the full failure lists are retained, not just assertion totals. All are missed by the old semantic comparator and detected by the revised comparator **without a crash**. Causes match the intended defects: removed `currency_supported` fails inventory; category changes fail category equality; price/total/quantity/unit operands fail value comparison; a fictitious shared-case exposure fails metric inventory; wrong candidate IDs fail candidate comparison; duplicate/foreign/missing participants fail participation checks. Requiring the old checker to miss a mutation is evidence of additional coverage, not evidence of completeness or of a correct oracle.

**Complete batch context:** unselected DC12's raw quantity change changes P11 demand from 80 to 50 and is detected in PO results, operands and participation. Unselected DC60's raw quantity change from 4 to 99 is detected in DB20 demand, ceiling/coverage and participation. All PO lines in the selected batches are traversed, including P46–P50 and P75/2 with no invoice participant. The initial registry excludes later DC69 while retaining initial reference data. This addresses the original selected-only coverage concern, subject to F2's alias gap.

**DC88 case-plus-line correction:** `derive_outcome` and `derive_issues` now select participation by both case and line. DC88's own confirmed L1 is not conflated with DC87's potential L1. A focused probe returns the expected fixture `auto_cleared` for the actual DC88 input; changing only DC88's in-memory participation class to unbounded returns `awaiting_review`. This tests an evaluation helper, not an executed business transition.

**Duplicate registry and identifiers:** records are now keyed by `(document, source_invoice_record_id)` and the registry is constructed once per derivation rather than once per selected case. Raw DC79/80 supplier/number pairs match; DC81/82 share a number but differ in supplier; DC83/84 share a supplier but have `INV-47643081` versus `inv-47643081`. Exact comparisons use these raw values. The latter pair remains a limitation control, not evidence that the invoices are distinct in production.

**Metrics:** `derive_metrics` computes price variance and invoice value from raw quantities/prices, and unsupported quantity value from raw demand/receipt results under the exactly-one-participant-confirmed condition. A separate Fraction calculation in the review probe verifies DC55, DC70 L1/L2, DC71 L1 and DC74: variances .0001/400/300, unsupported values 3000/2200, and their invoice values. The shared DB23 shortfall stays one PO-line quantity metric; the new regression rejects a per-case monetary exposure. No invented ceiling-excess metric is accepted.

## 4. R1 inventory and calculation independence

A separate enumeration in the review probe uses source rows/document sources, raw supplier/PO/item matches, repeated-line/mapping detection and the declared controlled extractor input. It does **not** use the revised `R1_CONDITIONS`, its `r1_inventory`, or authored check results to decide confirmation or the known-value result on these affected inputs. Labels identify source records and provide the expected result for comparison. It independently reproduces:

| Inventory measure | Presence reading | Confirmation reading |
| --- | --- | --- |
| Results changed from pass | 22 | 37 |
| Distinct cases changed | 13 | 17 |
| CSV observations changed | 17 | 29 |
| Real-provider PDF observations changed | 3 | 4 |
| Controlled-PDF observations changed | 2 | 4 |

There are **39 affected scoped observations**, including two already unavailable observations (DC24 L1 and DC61 L1). There are no discrepancies between the independently derived known-value result/code and the original labels on those observations. These are initial-stage, hypothetical reading comparisons, not 39 independent cases or executed checks.

DC38 contributes invoice and line observations only on the controlled-PDF path: its document source omits PO and PO-line values, and completed labels use `pass` for `required_fields`. DC16 uses printed `PO-02574` but declared injected `PO-O2574`, which does not resolve in its raw reference snapshot. Its source value must not be changed to support the injected value. DC39 has confirmed links and is not affected. The 017 DC16/DC38/DC39 entries have no invoice check observations and remain pending-render handoffs; they are not additional scored observations. DC14/DC15 have separate completed CSV and rendered PDF expectations. Rendering completes expected provenance; it does not prove a real provider extracted those fields correctly.

**AS09/DC15:** the raw supplier ID is absent. AS08 confirms S15B using remit-to/master evidence, and AS09 is labeled to auto-clear after a rerun with human matching provenance. Contract §§7.4 and 14.6 separate source references from confirmations. This is substantive support for separating field availability from link state, beyond a wish to preserve labels. It remains an unexecuted plan with no staged check-level label set. The reviewer-confirmation path does not make an absent raw cell present or constitute an exception resolution.

**DC61:** repeated line number makes the source key unusable. `line_unavailable_record_structure` explicitly labels `required_fields` unavailable with **null** code and `because: record_structure`; D16 item 5 supports unavailable line-key checks. It is not an ordinary absent known-value item. Null-code adoption/precedence is an authored convention needing explicit treatment if promoted to contract text; it should not be silently generalized to every structural defect or used to drop input findings.

**Independence limits:** the selected-case numerical derivation no longer reads expected metrics or expected numeric operands as its answer. `SELECTED` and `PO_LINES` remain pack assertions compared against that derivation. Record locators and plan IDs still come from evaluation metadata, which is appropriate for an offline comparator; no runtime rule implementation is imported. The tool is a fixture-focused evaluator, not a full second rule engine.

The implemented R1 inventory is less independent than its selected-case evaluator: it reads authored link results to identify unconfirmed states and uses authored `required_fields.result` as the base for alternative readings; its null-code expectation can be selected by authored `because`. This is disclosed in part by the pack, and the separate enumeration above validates the *current inventory*, but it does not make that inventory implementation a general independent oracle. One retained probe sets DC38's passing invoice `required_fields.code` to `missing_required_field`; `r1_inventory` plus `pending_render_checks` reports **zero failures**. This does not alter the counts. Treat it as a limitation of inventory-only checking, not a verified cross-path code check. Either narrow the “never skipped/evaluates” wording to the actual inventory comparison or add a bounded consistency check before claiming strict cross-path code coverage; no runtime/PDF rule engine is requested.

The helper `case_rows` still groups matching source record IDs without also filtering the anchor document in its final list, unlike the corrected duplicate registry. No collision is demonstrated in the selected original rows, so this is a recorded generalization limit rather than a further blocker or a demand for extra fixtures in this task.

## 5. PR1 clause-by-clause assessment and owner decisions

Option A and skip-option C are properly withdrawn. Replacing the contradictory §10.3 sentence rather than adding beside it addresses the original drafting defect. The remaining issue is what the replacement adopts.

| Proposed edit | Independent assessment |
| --- | --- |
| §5.4 Missing row | Coherent cross-reference change if the owner adopts known-value/link separation. It must not erase invalid-value findings or imply a missing raw link is confirmed. |
| §6 Gate legend / §6.1 items | Distinguishes known fields from confirmed link states; substantive clarification of ambiguous ownership, not proof that the old text already required D16. Exact invoice/line scope matters. |
| §10.2 `required_fields` prerequisite | The central semantic choice. Narrowing from all gate fields to known-value items changes the 22/37 hypothetical observations. Requires owner approval. |
| §10.2 `po_link` unmatched-reference sentence | Adoption of D16 item 4 and existing DC18/20/22 plus DC16 expectations. This is a separate convention from absent-field ownership; do not imply the valid source identifier itself is lexically unknown. Its resolution in this snapshot is unavailable. |
| §10.3 known-value list and gate conjunction | A coherent core resolution, with preserved §14.5 conditions. Passing the gate alone cannot clear a case. Generic invalid-known-value behavior already follows §5.4 unknown classification plus missing prerequisites; DC66/DC71 support it. |
| §10.3 structural exception | S7's DC61 convention needs narrow scope and explicit precedence. A repeated source key is different from a valid key with an unknown field. See F3. |
| §10.3 link paragraph / S5 effect table | Excluding source link fields from `required_fields` is an implication of the scope decision. Unconditionally forcing every invalid-ID link check unavailable and gate unmet is an additional, untested link-state prescription. Existing validation findings and independent link evidence must remain separate. See F3. |
| §14.6 clarification | Consistent with existing source/confirmation separation and AS09, without proving execution. It must not turn confirmation into correction of malformed source evidence. |
| §15 missing-known-value row | Useful alignment; the existing missing-PO row remains necessary. |
| §20 and maintained OpenSpec gate requirement | Need a later owner-authorized change record and coherent spec update. None is approved or applied here. “No label changes” can describe the reviewed development cases, not certify unseen sealed semantics. |

**A smaller coherent recommendation is available:** make the owner choose known-value/check ownership versus link-state ownership; enumerate the scopes; replace the contradictory §10.3 sentence; retain input findings, existing link prerequisites and all §14.5 gates. Do not add a universal invalid-identifier link/gate outcome. List that implication and missing fixture coverage separately. Keep DC61 as an explicit unresolved/adopted-convention item with a separately scoped decision, rather than concealing it in broad wording. This allows a coherent core R1 proposal without inventing new invalid-identifier policy; it does not permit silently approving DC61's disputed code or skipping its observation.

Owner decisions still required:

1. Adopt the known-value/link separation or choose a different consistent reading, with the exact affected clauses and scoped observation effects recorded. Label agreement alone is not the reason for approval.
2. Decide S5's scope: remove the blanket outcome, or explicitly propose/test the additional link-state behavior through an appropriately versioned follow-up. Preserve open input findings in either case.
3. Decide S7's two conventions separately: unmatched PO resolution and the repeated-line-key/DC61 null-code precedence. If adopted, restrict wording to the supported semantics; no frozen label rewrite is authorized here.
4. Record the boundary of the no-change claim: reviewed development bytes/expectations versus unverified sealed semantic compatibility. Public dependency inspection is sufficient for this review limitation; private access is not requested.
5. In 048 planning, adopt or revise D16 metric/explanation comparison, exact arithmetic strategy, code catalogue with 043, version scheme and issue scopes. Assign replay integration before end-to-end claims. G2 remains a separate possible future policy, not an approval or dependency of 048 under today's contract.

R1 blocks final affected-oracle approval, not further preparation. 047 independently blocks implementation. Replay ownership blocks replay acceptance claims, not isolated frozen-input arithmetic checks.

## 6. Numeric and preparation boundaries

The revised Decimal requirement correctly separates single-operation precision from unbounded accumulation. The permitted maxima have 15 quantity and 16 price coefficient digits; their product needs 31. Integer-coefficient probes independently confirm the maximum product, the half-cent carry example and the 28-digit per-invoice pre-discount total bound. Precision 28/30 can corrupt the large half-cent compared value, but both results exceed the maximum stated amount; this vector does not flip the line's pass/fail result. Products capable of matching a valid stated amount need at most 23 digits. Exact compared values still matter even when the decision stays fail.

The revised trailing-zero warning is appropriate: meaningful scale and raw source text are distinct. `d + ceil(log10(N))` is a sufficient accumulation bound for the stated positive bounded operands; there is no specified batch participant cap. Fixed precision 80 in preparation helpers covers these small inputs but is not a proof for arbitrary batches. The future implementation must size or use exact scaled arithmetic and fail visibly if exact computation cannot complete. **No arbitrary batch cap is introduced or required.**

D16's exactly-one-participant-confirmed metric restriction is now stated correctly; shared shortfalls and overlapping exposures remain separate. Nonliteral explanation comparison is reasonable, but the correct cause and evidence still matter. The pack expressly excludes citation-target/raw-text verification, displays and literal `because` matching from its current checker. These are limitations to carry into future acceptance tests, not a demand to implement them as runtime services now.

The retained probes generate source/rendered fixture output. They inspect source documents and authored completed labels; they do not parse rendered PDF geometry/text with an independent extractor or prove real-provider results. No visual/PDF extraction verification is inferred from generation or `complete_pdf` provenance.

Both action-step datasets remain unexecuted expectations. Removing DC78 from an evaluation input can yield demand 60 but proves no rejection, staleness, accepted rerun, import ordering or state transition. AS19/AS20 authored outcomes likewise prove no resolution execution. L1–L5/A3 and DC93 remain limitations, and current fixture passes are not production safety evidence.

## 7. Reproduction, evidence and final preservation check

Run from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 synthetic/.venv/bin/python tasks/evidence/xSyncrAI-048/rereview-evidence/probes.py > /private/tmp/xs048-rereview-results.json
```

The [review probe](rereview-evidence/probes.py) writes generated data only under a temporary directory and prints JSON. It reuses the implementer's runner to execute the original Appendix A verbatim and all 33 retained edits, but independently adds the adjacent-gap probes, raw-source R1 enumeration, metric samples, integer-bound checks and DC88 participation probe. It does not patch implementation or test files. [Retained results](rereview-evidence/results.json) include every regression failure cause and the empty failure lists of the newly missed mutations.

Evidence classification:

- **Independently run before writing new review evidence:** full focused validator, **5564 assertions, 0 failures, 38 cases, 70 local links**; output retained in [validator-before-review-output.txt](rereview-evidence/validator-before-review-output.txt).
- **Independently rerun, reused test definitions:** unchanged Appendix A against exact baseline/current; all 33 regressions; unselected DC12/DC60 raw mutations; existing DC38/DC18 inventory mutations. Results were inspected, not accepted from the implementer's report alone.
- **New independent probes:** F1's two null-limit mutations, F2's alias mutation, the R1 passing-code limitation, separate 39-observation enumeration, Fraction metric samples, integer bounds and DC88 case-plus-line probe.
- **Reused prior independent evidence:** the original review's full 38-case arithmetic trace; this targeted re-review did not repeat every original per-line derivation. It independently sampled changed metric logic and the numeric bounds.
- **Static/public-source inspection:** PR1 clauses, AS09/DC61 authored expectations, public digest dependencies and isolation/build boundaries. No sealed compatibility test was run.

Backlog `--check` and tracked whitespace checks pass. Local links, new-evidence whitespace and preservation hashes were checked at completion; see [preservation-check.json](rereview-evidence/preservation-check.json). Only this addendum and `rereview-evidence/` were added. The revised preparation, baseline, original review, original reviewer tests, implementation, contract, fixtures, goldens, runtime and statuses were preserved. No demo, reseal, private-root access, commit, push, archive or Done action occurred.

The implementation's exact allowlist does not include this newly requested addendum/evidence. The full-validator pass above predates those writes; a later full run would flag only review additions as outside that allowlist. No allowlist change or cleanup was performed to conceal that expected review-output limitation.
