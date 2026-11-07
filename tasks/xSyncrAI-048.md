# xSyncrAI-048 — Implement deterministic reconciliation rules

| Field | Value |
| --- | --- |
| Status | To Do |
| Owner | Unassigned |
| Dependencies | xSyncrAI-016, xSyncrAI-017, xSyncrAI-020 (Done); xSyncrAI-047 (To Do, blocks implementation) |
| Acceptance | [Backlog](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-048--implement-deterministic-reconciliation-rules) |
| OpenSpec change | None yet |

## Objective

Implement versioned, decimal-based reconciliation rules that pass the fixture tests. Implementation is blocked on [xSyncrAI-047](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-047--implement-exact-first-matching-and-ambiguity-handling), which needs 024, 043, and 046.

## Business-acceptance preparation — November 7, 2026

The [preparation note](evidence/xSyncrAI-048/business-acceptance-preparation.md) holds a traceable pack of 14 scenarios drawn from the development catalogues, separating 048 rule output from downstream outcomes. It also records open items, replay responsibilities, and a proposed Decimal precision requirement.

**This does not satisfy 048 acceptance.** It delivers no rule, engine, LangGraph pipeline, or intake work, and every listed result is a fixture expectation rather than observed behavior. Declared limitations are fixture-conformance expectations only. No catalogue, golden, contract rule, held-out commitment, private material, or runtime code changed.

## Independent closure — November 7, 2026

The [closure addendum](evidence/xSyncrAI-048/independent-closure-addendum.md) and its [retained evidence](evidence/xSyncrAI-048/closure-evidence/results.json) record F1–F4 as **PASS**, and preparation readiness as **PASS within stated limits**. Policy decisions remain pending. 048 stays To Do and blocked on 047, and no runtime acceptance is claimed.

[Section 13 of the note](evidence/xSyncrAI-048/business-acceptance-preparation.md#13-independent-closure) keeps the documented DC38, anchor-document, and sealed-compatibility limits. PR1, S7a, S7b, and G2 are not adopted.

## Open decisions

Five decisions are open in [section 10 of the note](evidence/xSyncrAI-048/business-acceptance-preparation.md#10-unresolved-decisions):

- which reading governs `required_fields`, and whether PR1's core separation is accepted, with separate choices on invalid link identifiers, the unmatched-PO convention, and DC61's repeated line key. PR1 is a proposal, not a wording change, and sealed semantic compatibility stays unverified;
- whether to open manifest gap G2 as a separate new-policy change, which does not block 048 as specified;
- which D16 conventions the 048 tests compare, without accepting a false cause;
- who takes the unowned replay integration gap, with no story created yet;
- whether the Decimal requirement becomes 048 acceptance, with no batch cap.

## Verification

Documentation-only checks pass through the [validation script](evidence/xSyncrAI-048/validate_preparation.py) and [mutation regressions](evidence/xSyncrAI-048/mutation_regressions.py), with results in [section 11 of the note](evidence/xSyncrAI-048/business-acceptance-preparation.md#11-selection-and-verification), the [validation record](evidence/xSyncrAI-048/validation-report.md), and the [mutation record](evidence/xSyncrAI-048/mutation-regression-report.md). The [independent review](evidence/xSyncrAI-048/independent-review.md) and [re-review addendum](evidence/xSyncrAI-048/independent-rereview-addendum.md) are preserved as received. Rule implementation and fixture tests are pending.
