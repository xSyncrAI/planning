# Tasks

Group 1 is planning and tracking work, and it can proceed before 047 is delivered. Groups 2–9 are implementation work and stay blocked until 047 is Done. The design ([D1–D17](design.md)) and the [spec](specs/reconciliation-rules/spec.md) govern each task.

## 1. Preconditions and agreements (no runtime code)

- [ ] 1.1 Merge the preparation branch through its own separately authorized workflow, per design D15; nothing is merged by this change. Verify the merge in one of two ways:
  - **Ancestry:** `git merge-base --is-ancestor 9691896671f5c8804639e4663c18f679c59b31dd origin/main` exits 0.
  - **Squash merge:** `git diff 9691896 origin/main -- tasks/xSyncrAI-048.md tasks/evidence/xSyncrAI-048` is empty, or shows only separately reviewed edits.

  Then replace this change's pinned links with relative links, and verify that they resolve.
- [ ] 1.2 After 1.1, update the **existing** `tasks/xSyncrAI-048.md` and its `tasks/README.md` row with this change's link, its gated decisions and its pending verification. Keep the status To Do, with the 047 blocker. Do not create a second record. Verify with `python3 scripts/render_backlog.py --check` and local links.
- [ ] 1.3 Record the owner's R1, S7a and S7b decisions, including the boundary on sealed compatibility, in the single contract-maintenance change named in D14. Record T1–T3 separately, as planning records; the executable table follows in 2.3. T2 explicitly includes the new processing diagnostic `exact_arithmetic_failed`, the up/down domain conversion, the conditional per-metric omission (D10, D7.2, D7.6–D7.8) and the adapter and 039/050 import compatibility acceptance. T1 includes the corrected companion rule for `invoice_value`. Verify that the maintenance change passes `openspec validate --strict`, that §20 is present, and that the maintained requirement text matches the decision.
- [ ] 1.4 Confirm or amend the proposed D4 agreement with 047 planning, covering reference resolution, supplier mismatch, candidate trust with its C1/C2/C3 basis, the repeated-mapping payload (mapped PO line, member lines, evidence, underlying records) and item verification. Until both plans accept it, D4 stays proposed. Any semantic difference requires a reviewed amendment to this plan, spec included; an adapter must not invent missing information. Verify that the agreement is recorded in both stories' plans.
- [ ] 1.5 Confirm the D11 handoffs (real-provider extraction → 046; end-to-end real-provider rules → 050; held-out → 064). Verify that each owning story's plan or task names the handoff.

## 2. Contracts and exact arithmetic

- [ ] 2.1 Add closed models in `src/contracts/rules.py` covering:
  - the D3 identities;
  - the D5 matrix, including reference-field findings;
  - the D6 subject grammar, with PO-line and qualified subjects;
  - applicability references and the D4 trust basis;
  - the D9 metrics;
  - the `derivation_failures` and `metric_omissions` diagnostics.

  Verify with model tests that each of these is rejected: unknown or label-shaped fields; positional operands; exponent decimals; a passing check with a non-null code; `result="processing_failed"`; a processing failure with a non-null category; a metric carrying a result; a row ordinal in a line subject; colliding subject keys.
- [ ] 2.2 Implement the D7 helpers on the single integer route:
  - signed `(c, s)` parsing;
  - rescaling up and down (down requires a zero remainder);
  - `to_domain` conversion to scales 3, 4 and 2 (redundant zeros accepted, nonzero discarded digits never rounded);
  - aligned sums and differences;
  - scale-adding products;
  - the nonnegative, scale-7-only half-up line rounding;
  - canonical signed wire text;
  - failed-derivation diagnostics and propagation.

  Verify with tests for:
  - every [prep §8](https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#8-implementation-requirement-decimal-precision-at-the-valid-schema-boundaries) vector;
  - sums of N = 9, 10, 11, 999, 1000 and 1001 maxima;
  - mixed magnitudes and scales across permutations;
  - totals with discount, zero and cancellation;
  - `0.125 → 0.13` with no failure;
  - the D7 paper examples (`1.2 + 0.003`; a negative variance `-10`; a negative expected total `-15`; the three metric-failure rows; a failed required operand);
  - the D19 conversion vectors: `40.0000`, `33.33330`, `999999999999.99900000`, `4000.000` and `0.0010` with their fewer-digit equivalents; `40.0000 × 33.33330 → 1333.33`; and `40.0001`, `33.33335` and `0.0005` failing their derivation without rounding;
  - rejection of a negative or wrong-scale input to the rounding helper;
  - canonical wire text for negatives, zero and trailing zeros;
  - injected conversion loss, giving `processing_failed` with a null result, blocking its dependents and leaving independent checks unaffected;
  - a lightweight 100,000-term integer sum, with its cost reported;
  - the algebraic per-invoice-cap vector.

  Record the D7.1–D7.5 invariant review.
- [ ] 2.3 Add the rule-version table (contract version, R1/S7a/S7b/T1–T3 state, catalogue digest, provisional flag). Verify with tests that an unknown version is refused and a provisional version is not acceptable.

## 3. Invoice and line checks

- [ ] 3.1 Implement `record_structure`, `input_validation`, `required_fields` (with D8 precedence and the decision-bound branches), `currency_supported`, `invoice_total_arithmetic` and `line_arithmetic`. Verify with unit tests from §11.2 (F1a–F5c, Z7), §15, the DC60/DC61-shaped precedence cases under each S7b state, the D8 precedence examples (proven price fail with a failed variance; a failed required operand; an ambiguous repeated-key discrepancy beside a proven failure on a unique line), two repeated line numbers, and the case of the same field error on two lines.
- [ ] 3.2 Implement `supplier_identity`, `po_link`, `po_line_link`, `unit_compatibility` and `unit_price_vs_po` over the D4 inputs, with the S7a branch decision-bound. Verify with unit tests for Z1/Z2, BOX against EA, an unsupported PO currency, a supplier-mismatched PO, an unconfirmed suggestion, a trustworthy empty set, and a repeated mapping.

## 4. Shared PO-line checks

- [ ] 4.1 Implement §12.1 eligibility, the §7.2/§7.3 typed reference findings (all conflicting rows and cells, affected PO lines and cases, blocked checks) and the §12.3 demand classes. Verify with unit tests for identical versus conflicting receipt rows, relationship conflicts, and receipts recorded on another PO line.
- [ ] 4.2 Implement `receipt_coverage` and `po_quantity_ceiling` with the D3 canonical shared identity, the §12.4 order and participant records. Verify with unit tests for R2-a–d2, C01, C02, R5-X and D4-a–c at the exact boundaries. Also verify that two case requests in one context reference one shared result, and that a supplied repeated mapping places its potential demand on its own PO line only (D4-a).

## 5. Duplicate detection

- [ ] 5.1 Implement registry-wide `duplicate_detection`, with candidate operands (identity, supplier, raw number, total, PO references, rejection state) and the three uncertainty scopes. Verify with unit tests for a different amount and PO, different confirmed suppliers, a case-only variant (L3), and each scope.

## 6. Evidence, metrics and issues

- [ ] 6.1 Emit applicability references, required citations (PDF-origin references unchanged; printed text never rewritten), acyclic derived references and the D9 metrics. Verify that tests reject each of these:
  - a missing citation;
  - a rewritten citation for an injected value;
  - a metric on a clean line or on a ceiling failure;
  - a metric emitted from a failed derivation (instead of being omitted and recorded);
  - a failure that suppresses a metric whose formula does not consume it (the reviewer's example must emit `unsupported_quantity_value` 1050, `invoice_value` 6300 and `po_line_shortfall` 10, recording only the variance omission);
  - an `invoice_value` emitted without another emitted line metric, or a diagnostic recorded for a metric that is merely not eligible or unavailable;
  - any metric absence serialized as zero;
  - a summed metric;
  - a cyclic lineage.
- [ ] 6.2 Emit issues and batch findings with the D6 subject grammar and payloads. Verify all D6 demonstrations (including two PO-line shortfalls in one case, a PO reference-field finding, two repeated line numbers and a repeated mapping), the unchanged-rerun case (same key and content) and the new-candidate case (same key, different content).

## 7. Path-separated snapshot conformance

- [ ] 7.1 Build a test-only harness:
  - It generates v0.1 and v0.2 into temporary directories and verifies the golden digests.
  - It feeds `runtime/` inputs only through 024/046 validation and 047 matching.
  - It uses each batch's initial composition, with DC69 excluded (D12).
  - It groups by document plus record.

  Verify with static tests that labels are opened only by the comparator.
- [ ] 7.2 Implement the D11 comparator:
  - structural invariants on every key;
  - rejection of duplicate observation keys and duplicate JSON keys before any lookup;
  - the reviewed table mapping `because` tokens to prerequisites;
  - gated sets declared per path and per decision;
  - cohort and path reports.

  Verify with mutation tests that each of these fails: a wrong code, operand, participant, citation or prerequisite; drift in the gated set; and a non-null code on DC38's passing `required_fields`.
- [ ] 7.3 Run the CSV suite (V3a) on all development initial compositions. Verify that every non-gated key matches in both cohorts, and record the 33 gated keys with their observed and labeled values.
- [ ] 7.4 Run the controlled-PDF suite (V3b) on DB4 (DC16) and DB16 (DC38, DC39) with their full contexts. Use the declared controlled outputs, through 046's deterministic validation, without a provider. Verify that every non-gated key matches the rendered controlled labels, and record the 5 gated keys. Report the suite separately from provider evidence.
- [ ] 7.5 Add the PDF-origin unit tests (V3c). Record the 4 real-provider gated keys, and the comparator entry point, as the 050 handoff. Do not run providers. Verify that the test report states that real-provider paths were not executed.

## 8. Changed inputs, isolation and adapter

- [ ] 8.1 Add the V4 changed-snapshot tests: DB23 with DC78 rejected; DB21 unchanged after a resolution; and DB1 plus DC69 in a constructed snapshot of the AS10 composition. Verify that each test asserts rule output only and claims no execution of AS10 or AS15.
- [ ] 8.2 Add the V5 isolation and invariant tests. Verify that they fail when any of these is injected: an import of `synthetic` or `validate_preparation`, an import of `decimal`, a `float` conversion or literal, or a true division `/` in `src/rules` (the single integer route, D7.1; these guards are not evidence of exactness), or an email field in rule input.
- [ ] 8.3 Add the adapter to 043's logical `checks` and lineage. Verify the adapter tests for correlation and acyclicity, and that the 044 tests are unchanged.

## 9. Integration checks and handoff

- [ ] 9.1 Run these checks and record the results in the task file:
  - workflow `make check POETRY=.venv/bin/poetry`
  - `backend/.venv/bin/python scripts/contracts.py check`
  - `openspec validate implement-deterministic-reconciliation-rules --strict`
  - `python3 scripts/render_backlog.py --check`
  - `git diff --check`

  While any gated key or provisional version remains, keep 048 out of Done.
- [ ] 9.2 Document the package, its rule-version table, the gated keys per path and the handoffs to 046, 049, 050 and 064 in `agentic-workflow/README.md`. Verify that its links resolve, and that it makes no claim about outcomes, extraction, replays or held-out material.

## Workflow follow-up

- Owner acceptance of the first non-provisional rule version; then sync and archive, only when separately requested.
- The replay gap ([prep §7](https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#7-replay-responsibilities-and-the-remaining-integration-gap)) still needs an owner before scenarios 6 and 13 can be claimed end to end.
- S5 and G2 remain deferred.
