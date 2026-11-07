# Independent review: xSyncrAI-048 business-acceptance preparation

**CHANGES REQUIRED — preparation only.** Reviewed November 7, 2026. The selected original arithmetic and fixture outcomes are consistent, subject to unresolved R1. The preparation overstates its validator's semantic coverage, understates R1's development-path impact, and proposes an incomplete contract clarification. No runtime acceptance is established. 048 remains **To Do**, with implementation blocked on 047.

## Reviewed identity and boundaries

Branch: `docs/xsyncrai-048-acceptance-prep`. HEAD, `origin/main`, and their merge base were all `61f121681515a22367ffdc2315478bcad298cb1f` (`xSyncrAI-015 DONE`). There is **no committed branch delta**. The reviewed worktree delta was one added index row in `tasks/README.md` and four untracked preparation files. The index was empty. The complete content of those untracked files was included in this review; `git diff` alone would omit them.

SHA-256 at review start, before adding this report:

| File (relative to repository) | SHA-256 |
| --- | --- |
| `tasks/README.md` | `dbdcaa0328b23e16d0da308dcfae969db5f8446dc6bf03a749b7bd376f81db07` |
| `tasks/xSyncrAI-048.md` | `2610bc68152f88a536d850bfa213d7515820bca25171c9b61ac7c73d5b2c2ee8` |
| `tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md` | `72985bb320d207c16909b4adec8a0814807863456db3c9ac969850b9f9d2ffcd` |
| `tasks/evidence/xSyncrAI-048/validate_preparation.py` | `b35233c34364d73e0f22ad7a0afee69d14233d27a76e11e730630f045c6c134f` |
| `tasks/evidence/xSyncrAI-048/validation-report.md` | `0822d3fbc38c000039b4ddb246c8a99f4f9a43fba6f2c6ab50e6b7760431cc5b` |

Instructions read: root README, task-index conventions, `openspec/config.yaml`, and [shared project conventions](../../../skills/xsyncrai-project-context/references/spec-driven-development.md). No applicable `AGENTS.md` was found. Governing sources: [fixture contract v0.1](../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md), [manifest v0.1](../../../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md), [manifest v0.2](../../../docs/product/xSyncrAI-Fixture-Manifest-v0.2.md), [D16](../../../openspec/changes/archive/2026-11-03-generate-structured-fixture-records/design.md), backlog JSON, delivered numeric domains and 008 release 2.0.0. Source versions are fixed by the HEAD above.

Read the selected authored catalogues DB01, DB13, DB14, DB19, DB20 in v0.1 and DB21–DB27 in v0.2, their templates and generated development labels; additionally the R1 case definitions in DB02, DB03, DB05–DB09, DB15 and DB18, and the controlled-PDF DC38 definition. Raw generated CSV records were located by provenance and then checked against authored inputs and labels. Label values were not the arithmetic oracle in the independent rational-number calculation.

Only this report was added. Implementation, contract, catalogues, goldens, backlog and preparation files were preserved. No private roots or held-out commitments were read; no sealing, real demo, commit, push, archive or status change occurred.

## Prioritized findings

### P1 — Semantic validation misses contract codes, compared values and participation

Location: [validator](validate_preparation.py), `compare_selected`, approximately lines 600–739; `PO_LINES` and `METRICS`; preparation §11.

The baseline reports 962 assertions and no failures. That does not substantiate the broader claim that all selected checks and compared values have been independently verified by this tool. Independent mutations of disposable generated output produced these results:

| Mutation, one at a time | Semantic-validator result |
| --- | --- |
| Fill DC87 raw `po_number` with DC88's valid PO number, leaving its line reference blank | Detected by explicit raw absence assertion |
| Change DC78 quantity from 30 to 20, retaining the full DB23 registry | Detected: line arithmetic changes, confirmed demand becomes 80 and coverage passes instead of failing |
| Change DB23/P76/1 coverage code from `receipt_coverage_shortfall` to `po_quantity_exceeded` | **Missed** |
| Change DB23/P76/1 ceiling compared limit from 100 to 101 | **Missed** |
| Change DC55 price-check compared `invoice_unit_price.exact` from 100.0001 to 100.0002 | **Missed** |
| Remove DC78 from DB23/P76/1 authored `participants`, retaining aggregate figures | **Missed** |

These tests deliberately run the semantic comparison after generation and golden verification. A fresh golden-digest comparison would reject every byte mutation; that establishes artifact integrity, not the correctness or independence of the arithmetic/check oracle. The comparison baseline is 784 assertions with no failures, and each of the four missed mutations also has no comparison failures. Appendix A retains a reproducible procedure.

Specific gaps:

- PO checks compare result and selected coverage figures, but do not enforce their codes/categories, execution states, ceiling compared values, full participation or case-level participation results. `PO_LINES` omits the selected arithmetic controls' P46–P50 lines entirely. These original controls are correct, but “other checks pass” is not fully covered by the script.
- Price decisions are recomputed, but price compared values are not. Total checks verify expected total without verifying every compared input or stated total. Metrics are checked against another literal dictionary, not independently derived there.
- `required_fields_impact` discovers blanks from label classifications, not raw cells. Case-only invoice-number assertions use label field values. Label provenance as a locator is reasonable, but these uses go beyond “labels only locate records.”
- `SELECTED` duplicates authored outcomes and nonpassing checks; both documents' focused tables are generated by the same functions. That is useful consistency checking, not a second independent oracle for those facts. A changed or missing passing check can also escape the nonpassing-only comparison.
- The duplicate registry appends every batch row once per selected case and associates those copies with the selected case rather than the row's actual case. Boolean duplicate existence happens to work for this selection, but this is not a reliable candidate-identity/count oracle.

**Required preparation change:** narrow claims to what is actually checked, and retain focused semantic tests covering codes, categories, complete check inventories, compared operands, participant sets and participant results. Independently derive metrics from raw inputs. Validate all PO lines relevant to selected cases while preserving the whole initial registry. Do not treat golden equality or another copy of an expected answer as proof of the answer.

The raw batch reader does retain all initial invoice participants; it does not simply sum selected cases. DB1 correctly excludes the later AS10 invoice DC69 while retaining initial reference rows. The omitted-participant finding above concerns validation of authored participation, not a claim that DC78 is absent from the original raw calculation.

### P1 — R1 option A is a semantic resolution, and its exact edit leaves a contradiction

Location: [preparation](business-acceptance-preparation.md), §5.1, lines 303–340; validator `required_fields_impact`.

The cited contract and D16 passages are accurately quoted. Contract §6.1 marks the three links as gate items; §10.2 says `required_fields` depends on gate fields; §10.3 says a missing gate field makes that check unavailable. Conversely, §10.3 separates confirmed links from known fields, §15's missing-PO example emphasizes link checks, and D16 explicitly separates link checks from known-value checks. D16 describes representation choices and cannot itself silently amend the governing contract.

Option A changes §10.2 to “Known-value gate items of §10.3” and **adds** a paragraph to §10.3. It does not replace or qualify the existing “A missing gate field makes `required_fields` `unable_to_evaluate`” sentence. The resulting contract would still contain both instructions. Calling this merely “wording only” also understates its check-level semantic effect under §19.3.

Its effect is broader than absent links. Excluding link items from `required_fields` also applies when a raw identifier is malformed/out of capacity, a present PO is unmatched, or identity remains unresolved despite populated source references. Input-validation findings must remain intact, and actual confirmation must still be required. A known raw string is not a confirmed link. Conversely, an authorized confirmation is not evidence that a missing raw source value has become present.

**Recommended resolution, not applied:** choose the D16 separation through an explicit owner-approved contract clarification, with a change-log entry, because it cleanly separates field availability from identity/link establishment and preserves the existing authored oracle. Replace the contradictory §10.3 sentence rather than appending around it; enumerate invoice and line known-value items; specify that unknown known-value items, including invalid values classified as unknown, yield `unable_to_evaluate` / `missing_required_field`. State separately that the gate also requires passing supplier/PO/PO-line checks. Preserve §5.4 input findings, §10.2 compatibility dependencies, and §14.5's open-issue and current-analysis conditions. Do not imply that passing those four kinds of checks alone establishes auto-clearance. Cover absent, invalid, present-but-unmatched and reviewer-confirmed links explicitly in the decision examples.

This is a recommendation for a reviewable resolution, not approval or an applied contract change. Until resolved, retain both readings as a documented conflict; do not skip `required_fields` as option C suggests, reinterpret labels silently, or rewrite frozen catalogues/goldens. If the owner chooses the literal alternative, plan versioned replacement evidence through the proper process; do not reseal here.

### P2 — The “12 cases” R1 impact is a structured-output subset, not all development paths

All 12 listed cases were independently traced, but the scanner skips labels without completed invoice checks. It never reads the v0.1 rendered labels. The authored [controlled-PDF catalogue](../../../synthetic/render/catalog/v0.1/development/pdf_controlled.json), DB16/DC38, uses `invoice_no_po` and `line_link_unavailable`. A fresh disposable v0.1 render confirms DC38 has `po_number.class: missing`, provenance `absent`, invoice and line `required_fields: pass`, `po_link: unable_to_evaluate` / `missing_po`, and outcome `awaiting_review`.

Therefore “across the development labels” and an oracle impact limited to 12 cases are incomplete. The 12-case table is correct **for completed structured-generator labels**. DC38 adds at least one distinct affected development case on the controlled-PDF path. Do not confuse distinct cases, affected scoped checks and repeated path observations. DC16's injected unmatched PO also belongs in the wider unresolved-link semantic assessment, although it is not an additional blank-PO example.

**Required preparation change:** label the current count's scope explicitly and inventory rendered-path impacts before finalizing R1. Preserve frozen labels. The report below verifies all 12 requested cases without treating their count as an exhaustive cross-path impact analysis.

## R1: all 12 structured cases

“Pass” below is the authored result, not approval of the disputed contract reading. Every case remains `awaiting_review` under either reading because link checks already block it.

| Case / authored catalogue | Raw absent link fields | Authored invoice / line `required_fields` | Relevant distinction |
| --- | --- | --- | --- |
| DC14 / v0.1 DB02 | PO, PO line | pass / pass | `po_link` missing_po |
| DC15 / DB03 | supplier ID | pass / pass | PO and line are present; supplier unresolved, PO unavailable |
| DC18 / DB05 | PO line | pass / pass | PO string is present but unmatched |
| DC20 / DB06 | PO line | pass / pass | PO string is present but unmatched |
| DC22 / DB07 | PO line | pass / pass | PO string is present but unmatched |
| DC24 / DB08 | PO, PO line | pass / **unable** | Line already has missing item and quantity, `missing_required_field`; do not overwrite this conflicting check |
| DC26 / DB09 | supplier ID, PO, PO line | pass / pass | Supplier uncertainty is batch-wide |
| DC36 / DB15 | PO, PO line | pass / pass | Trustworthy empty candidate set; independent line arithmetic failure remains |
| DC43 / DB18 | supplier ID, PO, PO line | pass / pass | Known invoice number scopes duplicate uncertainty; coverage uncertainty is batch-wide |
| DC85 / v0.2 DB25 | supplier ID | pass / pass | PO and line present; two remit-to matches do not confirm identity |
| DC86 / DB25 | supplier ID | pass / pass | Exact name, no matching remit-to; no identity confirmation |
| DC87 / DB26 | PO, PO line | pass / pass | Two trustworthy candidates; own checks remain unavailable |

A list of affected **cases** does not mean 12 changed invoice-scope observations. In particular, a blank line reference is line-scoped; DC24's line result is already unavailable. R1's final impact must be keyed by path, scope and check, with absent raw values distinguished from unresolved links.

## Scenario trace and independent results

The source column names committed authored catalogues under `synthetic/catalog/<version>/development/`. Generated `evaluation/plan-map.json` and field provenance map each case to its opaque runtime document and CSV record. I inspected those raw rows, the source definitions, invoice/line checks and relevant shared PO-line labels. A separate `fractions.Fraction` calculation checked all 38 selected cases' supported line arithmetic, stated-line totals, and emitted invoice/price metrics (136 assertions), without calling the preparation's arithmetic helpers. The following records the business conclusions, including manual receipt/demand derivation from complete context.

| Scenario / sources | Raw derivation and authored expectation |
| --- | --- |
| 1: DC01, v0.1 DB01 | 40 × 100 = 4000; stated and total 4000; demand/received/ordered 40/40/40. Initial DB1 contains DC01–DC13, not later DC69. Neighboring families do not affect P01. All checks pass; fixture auto-cleared. |
| 2: DC55, DB19 | 1 × 100.0001 rounds to 100.00, while PO price is 100.0000. `price_mismatch`; exact variance .0001 and invoice value 100.0001 display .00 and 100.00. Coverage/ceiling 1/1/1 pass. |
| 3: DC46–DC49, DB19 | 3 × 33.3333 = 99.9999 → 100.00: DC46 passes, DC47 stated 99.99 fails `line_arithmetic_mismatch`; its stated-line total 99.99 passes. 2.5 × .0500 = .125 → .13 for DC48 and each DC49 line; total .26. Their respective PO and receipt quantities equal 3 or 2.5, with separate PO lines for DC49. |
| 4: DC50, DB19 | 10 × 20 = 200 versus 210; 5 × 10 = 50 versus 40. Two line-scoped arithmetic issues. Stated amounts sum to 250; total passes. Quantity checks on both independent PO lines pass. |
| 5: DC72–DC73, v0.2 DB22 | Quantities 40 + 35 = 75, price 210, totals 8400 and 7350. R72A/B/C: 20 + 30 + 25 = 75; ordered 80. Shared coverage/ceiling pass, both fixture auto-cleared. DC74/75 remain in DB22 on different PO lines. |
| 6: DC76–DC78, DB23 | All three 30 × 250 = 7500; full demand 90, receipts 50 + 30 = 80, ordered 100. One `receipt_coverage_shortfall` of 10, three participating cases require review; ceiling passes. No per-case monetary allocation. Removing DC78 yields demand 60, but does not execute rejection or reruns. |
| 7: DC33–DC34, v0.1 DB13; DC57/DC59, DB19 | 40 + 40 = 80, receipts 80, ordered 60: coverage pass, `po_quantity_exceeded`. Each invoice is 40 × 8 = 320. DC57 demand 50.001 > received 50, ordered 60: shortfall .001, value .001 at price 1, displayed .00. DC59 demand 60.001, received 61, ordered 60: ceiling failure only. Stated amounts 50 and 60 pass rounding. |
| 8: DC74–DC75, v0.2 DB22; DC35, v0.1 DB14 | R74A's identical 30 rows count once, plus R74B 20 = 50 against 60; shortfall 10, value 2200 at price 220, invoice 13200. R75/2's 20 belongs to P75/2 and cannot augment P75/1's 25 against demand 40; shortfall 15, value 3450 at 230, invoice 9200. R35/1 conflict 30 versus 35 makes limit unknown; demand 30 and ordered 60 still give ceiling pass. Batch `reference_key_conflict`, not a case-level business shortfall. |
| 9: DC79–DC84, DB24 | DC79/80 share S79 and exact N79 despite different POs/totals 5500 and 6750: `possible_duplicate` both ways. DC81/82 share N81 but confirmed suppliers differ; totals 2820 and 3430, duplicate pass. DC83/84 differ only in number case; each 15 × 240 = 3600, combined P83 demand 30, receipts 30, ordered 40. They pass only under L3, not as proof of distinct real invoices. Full six-record registry retained. |
| 10: DC87–DC89, DB26 | DC87 30 × 265 = 7950 with blank PO/line; potential 30 on each candidate. DC88/DC89 each 40 × 265 = 10600, separately confirmed on P87A/B. A: 40 + 30 ≤ 100; B: 40 ≤ 50 < 70, unavailable rather than failed. Ordered 200 on both, so both shared ceilings pass. DC87's own participation remains unavailable on both; DC88 clears, DC89 requires review. R1 applies. |
| 11: DC85–DC86, DB25 | 20 × 255 = 5100 and 16 × 260 = 4160; zero exact ID matches. DC85 has zero exact-name and two remit-to matches; DC86 has one exact-name and zero remit-to matches. No A1 confirmation. Arithmetic/total pass; identity, links and duplicate checks unavailable. Both PO lines' coverage and ceiling unavailable from batch-scope uncertainty, even with receipts/ordered 20 and 16. R1 applies. |
| 12: DC62/DC64, v0.1 DB20 | DC62 5 BOX × 12 = 60 versus PO EA: `unsupported_unit_conversion`, not a business exception; price and both quantity checks unavailable despite matching numerals. DC64 6 × 7 = 42 with blank tax: no computable total; `required_fields` unavailable / `missing_required_field`. Its valid quantity still gives 6/6/6 and passing quantity checks. Other DB20 cases were retained and have separate PO scopes. |
| 13: DC70/DC71, DB21 | DC70 lines 8600 and 6000 sum to 14600 versus 14700: total failure, L1 price variance 40 × (215 − 205) = 400, L2 shortfall 20 − 10 = 10 and value 3000. DC71 L1 variance 30 × (215 − 205) = 300; L2 quantity 10.0001 invalid, not rounded. L2 product and quantity checks unavailable, `excess_precision` input issue; price can still compare. Stated total 6450 + 2200 = 8650 passes. AS19/20 labels leave other blockers open. |
| 14: DC90–DC93/FC02, DB27 | 35 × 215 = 7525, 28 × 220 = 6160, 22 × 225 = 4950; respective PO prices 205/210/215 give variances 350/280/220. DC93 18 × 230 = 4140 agrees with PO. All quantities equal receipt and ordered limits. E90–E93 claims do not alter those comparisons; FC02 is `unsupported_layout`, not parsed evidence. Rendered DC90 cites $215/$199 as context; DC93 price check cites no message. No runtime/model safety result follows. |

DB19's complete initial registry is DC46–DC59; DB20's is DC60–DC68. Their unselected controls were retained when assessing context. DB22 includes P75/2 even though it has no invoice demand. All shared results above are counted once per snapshot/PO line/check, not once per participant. Original strict codes and compared values inspected here agree with the contract, except for the explicitly unresolved `required_fields` reading; the mutation findings show where the validator fails to enforce that agreement.

## Decimal review and remaining planning choices

The migration and accepted wire patterns agree: positive quantities have scale 3 and magnitude below 10^12; positive prices scale 4 below 10^12; nonnegative stated money scale 2 below 10^16. I independently multiplied integer coefficients, rather than relying on the validator's Decimal calculation:

- `(10^15 − 1)(10^16 − 1) / 10^7 = 999999999999998900000000.0000001`: 31 coefficient digits. Half-up gives `999999999999998900000000.00` (26 digits).
- `999999999999.999 × 999999999995.0001 = 999999999994999100000000.0049999`. Exact half-up gives `.00`; precision 28 gives intermediate `.0050` and final `.01`. Precision 30 also crosses this rounding boundary; 31 preserves it.
- Both of those expected amounts exceed every valid stated amount. This counterexample changes a compared value, **not** the pass/fail decision. Any positive product that could round to a valid stated amount is below 10^16 and has at most 23 significant coefficient digits at scale 7. Thus the corrected claim about precision 28 and this per-line arithmetic decision is sound. It is not a theorem about arbitrary accumulations or every rule decision.
- The near-capacity passing vector yields `9999999999999990.00`; the minimum product is `.0000001`, rounding to `.00`.
- With valid unique line numbers, an invoice has at most 2,147,483,647 lines. Its maximum nonnegative pre-discount total is `(2147483647 + 2) × 9999999999999999.99 = 21474836489999999978525163.51`, requiring 28 digits. This is a **per-invoice** bound.
- Two maximum quantities sum to `1999999999999.998`, beyond the input quantity capacity but valid as a derived value. A batch has no specified participant-count cap. For N bounded positive inputs, a sufficient coefficient precision is `d + ceil(log10(N))` (d=15 for quantities, 18 for money); no fixed precision suffices for an unbounded N. The note's 10^16-quantity / 10^13-money examples are sufficient bounds for precision 31, not allowable batch limits.

Recommend sizing exact accumulation from actual operand counts/coefficient lengths or using scaled integers, with explicit rounding only at the required boundary. Preserve raw redundant zeros while using value-based scale for the calculation: legal trailing zeros do not increase meaningful precision, and trapping `Rounded` on an unnormalized long coefficient can reject an otherwise exact operation. Traps must fail visibly with `processing_failed` and a null ordinary result, never manufacture `fail`, `pass` or `out_of_range` for a derived value. They are a safety guard, not a substitute for enough precision.

Section 10's request to decide whether to impose a batch cap is unnecessary to resolve precision and should not become a planning dependency. **No arbitrary batch cap is recommended or approved.** Specify unbounded-count arithmetic requirements in the 048 plan; select an implementation strategy there. The validator itself uses default-context additions in `recompute_po_lines` and fixed precision 80 elsewhere; it is suitable only for its small evaluation inputs and is not an implementation of this proposed runtime requirement.

## D16 and meaningful acceptance

Strict comparison should include scope, execution state, result, contract code/category, exact numeric operands/results and required evidence. Decimal equality is value equality; display strings do not decide checks. A null reason code where the contract supplies no token must not become an invented business code.

Not requiring literal `because` token equality is appropriate: those tokens are authored explanations, not a contract vocabulary. It must not mean accepting a false causal explanation. An alternative explanation still needs to identify the correct missing prerequisite, conflict, affected PO line, or potential-demand uncertainty and cite supporting evidence. Checking only the outcome while dropping that distinction would destroy meaningful acceptance for DC35 versus DC74, or DC87 versus DC89.

D16 item 7 says unsupported quantity value is emitted only with **exactly one participant, and that participant confirmed**. The note's shorthand “exactly one confirmed participant” should retain this stronger qualification; one confirmed participant plus other potential/unbounded participants does not qualify. PO-line shortfall requires all participating demand confirmed. This avoids allocating the DB23 shortfall to three invoices and avoids claiming a known shortfall for DB26. Invoice value accompanies emitted price/quantity metrics; price variance is signed `(invoice − PO price) × quantity`; overlapping metrics must not be added. No ceiling-excess metric should be invented. These conventions preserve useful business acceptance when explicitly adopted in test design, without making them authority to suppress contract-required check observations.

## Planning, implementation and execution boundaries

| Decision or dependency | What it blocks |
| --- | --- |
| R1 consistent wording and path/scope impact | Final approval of the affected 048 test oracle; unresolved alternatives can be investigated during planning, but cannot be silently frozen into an approved plan |
| D16 metric/explanation comparison and complete strict check coverage | Final test-design acceptance; independent preparation can continue meanwhile |
| Exact arithmetic/accumulation strategy, check-code catalogue with 043, rule-version scheme, stable issue scopes | Design choices the 048 plan must specify; no new batch cap is required |
| 047 and its matching prerequisites | 048 implementation; 047 remains To Do, depending on 017, 024, 043 and 046 |
| G2 | Neither planning nor implementation of 048 under the current contract; it is a separate proposed policy only, with no fixture outcome invented or approved here |
| Replay integration owner/harness | End-to-end replay acceptance claims, not frozen-snapshot rule-test planning |

Fixture outcomes, future rule outputs and execution evidence remain distinct. Both development `action-steps.json` files say `executed: false`. Computing DB23 demand 60 after removing DC78 proves only a changed-input arithmetic expectation. It does not prove authorized rejection, immutable snapshots, atomic import, staleness of DC76/DC77, rerun ordering, or preservation of DC77's null current outcome. Likewise AS19/20 labels do not prove resolution execution or the inability to close an input issue. The pack correctly identifies the unowned replay integration gap; the staged labels cannot close it.

L1–L5, A3 and DC93 remain fixture-conformance limitations. In particular DC81/82 are the legitimate negative duplicate control; DC83/84 expose L3 and cannot establish production-safe duplicate detection. G2 would require a separately reviewed policy/contract and fixture-version change; this review neither requests nor approves one.

## Checks run and limitations

- Ran `PYTHONDONTWRITEBYTECODE=1 synthetic/.venv/bin/python tasks/evidence/xSyncrAI-048/validate_preparation.py` before adding this report: **962 assertions, 0 failures, 38 cases, 63 local links**. Its own generated development directories were disposable; it rendered v0.2, checked backlog/status/links and compared golden digests.
- Separately generated and verified development v0.1 (200 files) and v0.2 (90 files) in temporary directories. Read complete initial CSV composition and authored label structures. Independently checked 38 selected cases with rational arithmetic and integer coefficient bounds, as detailed above.
- Ran the six mutations above on disposable copies, restoring each file after comparison and recreating Dataset objects to avoid cached rows. No authored catalogue or golden was mutated. The implementer's reported 14 temporary mutations were not available as retained tests and were **not** counted as reproduced coverage.
- Generated a separate v0.1 development render (91 files) to confirm DC38's completed label. This was source-to-fixture rendering, not a demo, extraction-provider call or runtime rule run. No PDF visual-layout acceptance is claimed.
- Inspected runtime sources for preparation/rule-check references (none found), Compose build contexts/mounts, Docker COPY lists, and the API Dockerfile-specific allowlist. `tasks/` is excluded from the API build context and outside workflow/frontend build contexts, and no configured runtime mount exposes it. The script stays evaluation tooling. No Docker or future model-prompt isolation test was run; future payload construction must enforce §19.4 as well.
- No exhaustive rule-engine test suite, held-out evaluation, database transition test, real demo, provider evaluation or replay execution was performed. None exists in this preparation's evidence.

The script's delivery allowlist excludes this newly requested report. A full rerun after adding it would flag the review artifact as outside its original five-file scope; that is a review-output scope limitation, not a new runtime defect. The validator and its allowlist were preserved.

## Appendix A: reproducible mutation procedure

Run the following as a temporary Python script using `synthetic/.venv/bin/python` from the repository root. It generates and verifies only disposable development output. It exercises `compare_selected` directly to distinguish semantic detection from golden byte-integrity checks. Expected results at the reviewed identity: baseline empty failures, first two mutations detected, last four missed. The procedure is retained here as review evidence, not a runtime test dependency.

```python
import csv
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path.cwd()
spec = importlib.util.spec_from_file_location(
    "prep", root / "tasks/evidence/xSyncrAI-048/validate_preparation.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
with tempfile.TemporaryDirectory(prefix="xs048-review-") as tmp:
    base = Path(tmp)
    for key, version in (("v01", "v0.1"), ("v02", "v0.2")):
        for command in ("generate", "verify"):
            subprocess.run([sys.executable, "-m", "synthetic", command,
                            "--dataset", version, "--out", str(base / key)],
                           check=True)

    def datasets():
        return {k: v.Dataset(k, base / k) for k in ("v01", "v02")}

    def check(name):
        checks = v.Checks()
        v.compare_selected(datasets(), v.parse_domains(), checks)
        print(name, checks.failures)

    def mutate_label(name, version, relative, change):
        path = base / version / relative
        original = path.read_bytes()
        value = json.loads(original)
        change(value)
        path.write_text(json.dumps(value))
        try:
            check(name)
        finally:
            path.write_bytes(original)

    def mutate_raw(name, case, column, replacement):
        ds = v.dataset_of(datasets(), case)
        row = ds.case_rows(case)[0]
        batch = ds.label(case)["identity"]["batch"]
        folder = ds.root / "runtime" / ds.plan[batch]["token"]
        for path in folder.glob("*/invoices.csv"):
            original = path.read_bytes()
            with path.open() as handle:
                rows = list(csv.DictReader(handle))
            hits = [r for r in rows if r["source_invoice_record_id"] ==
                    row["source_invoice_record_id"]]
            if not hits:
                continue
            hits[0][column] = replacement
            with path.open("w", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            try:
                check(name)
            finally:
                path.write_bytes(original)

    check("baseline")
    po = datasets()["v02"].case_rows("DC88")[0]["po_number"]
    mutate_raw("filled DC87 PO", "DC87", "po_number", po)
    mutate_raw("shared demand", "DC78", "quantity", "20")
    batch = "evaluation/batches/DB23.json"
    mutate_label("wrong coverage code", "v02", batch,
        lambda j: j["po_lines"]["P76/1"]["receipt_coverage"].update(
            code="po_quantity_exceeded"))
    mutate_label("wrong ceiling limit", "v02", batch,
        lambda j: j["po_lines"]["P76/1"]["po_quantity_ceiling"]
            ["compared"]["limit"].update(exact="101"))
    mutate_label("wrong price operand", "v01", "evaluation/labels/DC55.json",
        lambda j: j["checks"]["lines"]["1"]["unit_price_vs_po"]
            ["compared"]["invoice_unit_price"].update(exact="100.0002"))
    mutate_label("missing participant", "v02", batch,
        lambda j: j["po_lines"]["P76/1"].update(
            participants=j["po_lines"]["P76/1"]["participants"][:2]))
```
