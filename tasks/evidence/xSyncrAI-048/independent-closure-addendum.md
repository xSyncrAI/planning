# Independent closure review — xSyncrAI-048 preparation

November 7, 2026. Narrow closure review of F1–F4 in the [re-review addendum](independent-rereview-addendum.md), preserving that addendum and the [original independent review](independent-review.md).

| Verdict | Result |
| --- | --- |
| **A. F1–F4 closure** | **PASS.** The two demonstrated validator gaps are closed; PR1 now meets the bounded drafting and evidence-qualification criteria. No blocking finding remains from F1–F4. |
| **B. Preparation-pack readiness** | **PASS within its stated limits**, as preparation for owner decisions and 048 planning. This does not approve the disputed test oracle, runtime behavior, rendered-PDF extraction, or executed replay acceptance. |
| **C. Policy approval** | **PENDING OWNER DECISIONS.** The narrowed PR1 is ready for owner review; this review does not adopt it, S7a, S7b, D16 conventions, or G2. |

**048 remains To Do and implementation remains blocked on 047.** Fixture expectations, evaluation-helper results, future rule outputs, and executed state transitions remain separate kinds of evidence.

## Reviewed identity and preservation

Branch: `docs/xsyncrai-048-acceptance-prep`. HEAD: `61f121681515a22367ffdc2315478bcad298cb1f`. No staged changes. The tracked diff is still exactly one To Do row in `tasks/README.md`; the preparation files and both previous independent reports are untracked. A tracked-only diff therefore does not describe this candidate. I inspected the current preparation contents and the exact validator delta against the retained R3 validator.

The complete pre-review SHA-256 inventory is [reviewed-files.json](closure-evidence/reviewed-files.json). The exact [validator diff](closure-evidence/candidate-validator.diff) and [tracked diff](closure-evidence/tracked.diff) are retained. Principal candidate identities:

| File, relative to this directory | SHA-256 |
| --- | --- |
| `validate_preparation.py` | `0ee18bb15c159e91066ccf06a1af4ea9fef57fd70e13c4b13fe93e2667cf0739` |
| `mutation_regressions.py` | `76e1fc4f26c384e5c0e13fbd47685a6ecb44ceede5b3cb6d23c322e6d6a79225` |
| `business-acceptance-preparation.md` | `63acff15eb4bb332e22874f853b1443be2ef938086b650ffc8ea23287b8150a9` |
| `mutation-regression-report.md` | `568705cbbbe0a6350890f32e5bb5c57757b8f1119ff254f94da238c1d73a279b` |
| `validation-report.md` | `9c7a02114fb7efc8c47b966cba6ae00451a1c1f2ce577287e548f1f49494083e` |
| `baseline/validate_preparation.r2.py` | `b35233c34364d73e0f22ad7a0afee69d14233d27a76e11e730630f045c6c134f` |
| `baseline/validate_preparation.r3.py` | `bc12b25dc53044ce1428c13e11801d91acdb74e2f1a33dfb8490a1db8fca809c` |
| `independent-review.md` | `3390a55b325056cbffcd716e78284a5a6b65bde725d5864c4f11630d8f34364e` |
| `independent-rereview-addendum.md` | `0e37ce1f5d097015e80ee52cab6c15bedbe44932b6bdece5c98becc91db773af` |
| `rereview-evidence/probes.py` | `c6d4013894df8d0ab3935fc1620662259caa203eb8af0ec9d7deed1d08d93654` |

R2 matches the original reviewed validator digest; R3 matches the validator digest recorded in the re-review, including its independently retained inventory. All original report, probe, result and baseline digest guards pass. Appendix A's extracted code remains `3f9f10d06d90f3e6854cf48f83acb9957a04e6ce0810fcdbe6e4a1927215161c`.

The earlier interrupted-turn authorship audit remains as recorded in the re-review: no implementation write was issued by this reviewer, but no complete pre-interruption hash snapshot exists. I do not attribute the dirty tree or candidate fixes to myself. In this closure review, only this addendum and `closure-evidence/` were written; existing candidate files were not edited or restored. Final hashes confirm preservation.

Instructions consulted: root README, task conventions, `openspec/config.yaml`, and shared project workflow conventions. No applicable AGENTS.md was found. This is a review, not an OpenSpec implementation or policy-update workflow.

## F1 — closed: unknown receipt limit

**Locations:** `validate_preparation.py:712` (`compare_operands`), `:1074` (`compare_batch`); preparation §11.

The null-limit special branch no longer bypasses operand comparison. The expected operand set is always `confirmed_demand`, `potential_demand`, and `limit`. Set equality rejects omissions and extras. Known quantities are independently derived from raw batch rows and compared by exact value; the limit must be a present key whose value is exactly JSON null. A missing key is not accepted as null.

The original independent mutations were rerun against R3 and current, without changing their statements:

| Original probe | R3 | Current |
| --- | --- | --- |
| DC35 potential demand 0 → 999 with unknown receipt limit | Missed | Rejected: wrong potential operand |
| Omit that potential operand | Missed | Rejected: operand inventory and value |
| DB23 duplicate physical identity hiding pass/empty participation | Missed | Rejected: identity, result, code/category and participation |

The first two current runs yield one and two failures respectively, with the actual causes retained in [results.json](closure-evidence/results.json). Six additional independent tests remove or falsify each of the three operands; all are rejected without crashing. The supplied controls reject null changed to zero or 35, unknown changed to pass, and unknown changed to a numeric failure. Clean selected comparisons pass. Thus known demand stays checked while uncertainty stays unavailable; the fix does not manufacture a numeric answer. This closes the selected exact-compared-value defect, not a previously demonstrated runtime false clearance.

## F2 — closed: PO-line identity and raw-row handling

**Locations:** `validate_preparation.py:175` (`repeated_json_keys`), `:307` (`recompute_po_lines`), `:1074` (`compare_batch`).

The evaluation comparator collects physical identities and checks their counts before looking up computed results. It subsequently validates each admitted entry, rather than reducing aliases to a last-entry-wins dictionary. The original first-alias probe now reports five failures. Identical physical aliases are rejected in either order; the contradictory last-alias control also detects result/code/category and missing participants. A repeated JSON object key is independently detected with `object_pairs_hook` before its overwritten value can disappear from acceptance. Rejection is sufficient; the validator need not recover the discarded JSON member as another valid observation.

Raw reference rows have different semantics from duplicate evaluation entries. Under contract §7.2, identical repeated raw PO rows count once and remain allowed. The identical-row control passes before and after. Conflicting raw rows are retained, generate `reference_key_conflict`, and make the ordered limit unknown under §12.3/§12.4 step 0; the conflicting row cannot supply a chosen ordered quantity. The supplied first-row conflict regression is rejected for unavailable ceiling, exact null limit, participant results and missing reference finding, not merely for changed golden bytes.

Additional independent derivation probes place an ordered-quantity conflict first and last, and a unit-price conflict first and last. All four produce a reference finding, `ordered: null`, and an unavailable ceiling. The conflict is not resolved by input order. These checks establish the bounded raw-PO behavior added here. They do not certify every downstream price, link or receipt effect for arbitrary conflicting PO records; no fixture defines a full such result set, and this review does not invent one or require a general rule engine.

All **11 focused regressions and six controls** were independently rerun using the retained implementer definitions. Every regression is missed by exact R3 and detected by current without a crash; every control has the expected behavior in both. Failure causes were inspected. This establishes coverage of these mutations, not completeness.

The original unchanged Appendix A was also run against exact R2 and current: clean comparisons pass, filled DC87 PO and shared-batch demand corruption remain detected, and all four original code/operand/participation gaps remain closed. The earlier 33-test suite and unrelated arithmetic suites were not repeated.

## F3/F4 — closed as preparation findings, not policy decisions

**Locations:** preparation §5.1, especially lines 365–443; decision table §10; validator direct-dependency checks around line 1749.

**F3:** S5 is expressly withdrawn. Neither the core replacement nor the invalid-identifier effects row prescribes a universal unavailable link or unmet gate. The remaining implication of S1—excluding source link values from `required_fields`—is disclosed. Contract §5.4 findings remain open and block clearance under §14.5, while independent confirmation/candidate routes remain governed by §10.2 and §14.6. Missing fixture coverage is explicit. This is the smaller coherent proposal requested by the re-review, without adding an untested invalid-identifier outcome.

S7a and S7b now have separate owner choices and optional clauses. S7a adopts D16 item 4's unmatched-PO convention; it does not redefine a valid present identifier as a missing raw value. S7b is restricted to repeated line numbers within one invoice, with null-code precedence at that key only. It expressly preserves the repeated-line finding and does not suppress a proven failure elsewhere. Its null-code precedence is an authored convention proposed for adoption, not something D16 alone amends into the governing contract.

I checked D16 items 2, 4 and 5, the development DB20 catalogue, the `line_unavailable_record_structure` template, and generated labels. DC60 has conflicting invoice dates: invoice `record_structure` fails with `record_structure_conflict`, invoice `required_fields` is unavailable with `missing_required_field`, and its line required-field checks pass. DC61 repeats line number 1: invoice structure fails with `repeated_line_number`, invoice `required_fields` passes, and that line key's check is unavailable with null code. D16 item 5 supports unavailability; the null code comes from the template/label and is precisely the separate S7b decision. This supports the revised distinction, not a blanket structural exception.

AS08/AS09 in manifest §7.1 support the source-reference/confirmation distinction, but are an **unexecuted plan**. The narrowed PR1 and effects table now say so. No action-step expectation was treated as evidence of execution.

**F4:** the public seal digest block names templates, manifest and catalogues; the public preservation test enumerates frozen artifacts. The proposal now separates that direct byte/dependency observation from **unverified semantic compatibility with unseen sealed labels**. The validator's assertion no longer says a contract edit is free of frozen effects. A missing literal reference is not a transitive-dependency or semantic proof; the revised text does not use it as one. No private material was inspected and no reseal was performed or required.

## Remaining limits and their effect on readiness

**DC38 passing-code miss remains reproducible.** The unchanged independent probe adds `missing_required_field` to the passing invoice `required_fields` check in generated `evaluation/labels/pdf_controlled/DC38.json`. `r1_inventory` plus `pending_render_checks` still reports zero failures. A strict cross-path code verifier should reject it, but the inventory is expressly not that verifier. Preparation lines 305 and 647–661 now say its base results/link results are authored and it does not verify cross-path codes. DC38 is outside the 38 selected CSV cases' strict check coverage. The mutation changes neither raw link state nor the inventory's hypothetical reading counts. It therefore does not invalidate the narrowed inventory claim or reopen F1–F4. It must not be cited as verified DC38 code coverage or PDF extraction acceptance.

**Unfiltered anchor-document lookup remains a reuse limit.** `Dataset.case_rows` selects its anchor by document/record, then groups only by source record ID. My independent comparison included the document predicate and checked equality for all 38 selected cases, including later occurrences in the search space: no extra or omitted rows. Thus this defect does not change the selected derivations. It would matter for another dataset containing a same-ID record in another document. The pack discloses it, and the module explicitly forbids reuse as the reconciliation engine. Any broader reuse needs a new scoped review; no fix or general-engine requirement is imposed here.

The changed derivation still uses raw rows for quantities and reference conflicts. Labels locate source records and provide expected comparison values; they do not supply the new arithmetic answers. Complete batch participation is preserved by traversing every computed PO line in the selected batches. The original missing-participant/shared-demand probes remain effective. Earlier independent DC12/DC60 raw-context evidence is reused rather than rerun as an unrelated suite.

The preparation and evaluator remain outside runtime/model inputs: no runtime imports were added, the inspected service sources have no references to this validator, and the root backend build allowlist excludes `tasks/`. This is repository/build evidence, not a new deployment certification. The existing PDF-source/rendered-label, exact-arithmetic, D16 explanation/metric, and replay limitations in the previous review remain applicable. No claim about executed business behavior follows from these helper tests.

## Exact decisions still awaiting the owner

1. **R1 core:** adopt S1–S4/S6's known-value/link separation or choose another coherent reading. Record changes to §§5.4, 6, 10.2, 10.3, 14.6, 15 and 20 and the maintained gate specification through the proper change. Agreement with current labels is not approval. This blocks final affected-oracle approval, not continued preparation.
2. **S7a:** adopt the unmatched-PO convention in §10.2 with R1 or review it separately. This is distinct from source-field ownership.
3. **S7b:** adopt the repeated-line-key null-code precedence in §10.3 or retain DC61 L1 as an explicit unresolved oracle conflict. Do not skip it or rewrite the frozen label.
4. **Invalid identifiers:** leave link outcomes to existing clauses, as the narrowed proposal recommends, or authorize a separate versioned, tested policy follow-up. There is no new blanket S5 outcome to approve in this pack.
5. **Evidence boundary:** record development-byte/expectation preservation separately from unverified sealed semantic compatibility with any R1 decision.
6. **Remaining 048 planning choices:** D16 metric and meaningful nonliteral explanation comparison, exact arithmetic including unbounded batch accumulation, code catalogue/versioning/issue scopes, and replay ownership before replay acceptance claims. G2 remains only a possible separate future policy and does not block current-contract 048.

No decision above lifts 047's implementation dependency. Preparation approval does not approve runtime acceptance or any proposed policy.

## Reproduction and evidence classification

Run from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 synthetic/.venv/bin/python tasks/evidence/xSyncrAI-048/closure-evidence/probes.py > /private/tmp/xs048-closure-results.json
python3 scripts/render_backlog.py --check
git diff --check
```

The [new review runner](closure-evidence/probes.py) generates and golden-verifies disposable development v0.1/v0.2 output, generates disposable rendered output, and restores every mutation. It executes the original independent F1/F2 and DC38 **source blocks unchanged** from the hash-verified preserved probe file (dedenting only for execution). It deliberately does not invoke that file's unrelated 33-regression, full R1 enumeration, metric and Decimal suites. Original Appendix A is extracted verbatim by its retained runner. No original probe file was edited.

Evidence distinctions:

- **Independently rerun original reviewer probes:** R3/current F1/F2 blocks, current DC38 block, and R2/current Appendix A.
- **Independently run reused implementation tests:** all 11 closure regressions and six controls, with complete failure lists retained.
- **New independent checks:** six operand mutations, four direct raw-PO conflict/order derivations, all 38 anchor-document comparisons, and DC60/DC61 raw/label inspection.
- **Static checks:** governing clauses, narrowed PR1, D16, manifest action expectations, public digest source, exact validator diff, identities and runtime references.
- **Reused earlier independent evidence:** full selected arithmetic traces, 33 regressions, DC12/DC60 context mutations, R1 counts, numeric bounds and replay limitations. Implementer-reported broader passes were not substituted for the focused independent results.

[Results](closure-evidence/results.json) retain actual failures rather than assertion totals. [Final checks](closure-evidence/preservation-check.json) record candidate/report/baseline preservation, links, whitespace and backlog status. The full validator main and unrelated suites were not rerun; its hardcoded delivery allowlist also predates this new review output. No allowlist was modified to conceal review additions.

Only new independent review evidence was written. Contract, catalogues, fixtures, goldens, runtime, original reports/probes, baseline validators and backlog statuses remain preserved. No demo, private-root access, reseal, commit, push, archive or Done action occurred.
