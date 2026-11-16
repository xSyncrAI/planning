# Proposal: Implement deterministic reconciliation rules

Story: [xSyncrAI-048](../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-048--implement-deterministic-reconciliation-rules).

- **Status:** the backlog, task and index status stays **To Do**. The OpenSpec artifact status is not the story status.
- **Blocker:** implementation is **blocked on [047](../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-047--implement-exact-first-matching-and-ambiguity-handling)**, which is To Do. Planning, preparation integration, owner decisions and the proposed 047 agreement can proceed now.
- **Dependencies:** no dependency changes.
- **Revision 2** answers the [independent planning review](../../../tasks/evidence/xsyncrai-048-independent-planning-review.md). The finding-to-change mapping is in design D16. **Revision 3** addresses the open F2–F4 findings of the [re-review addendum](../../../tasks/evidence/xsyncrai-048-independent-rereview-addendum.md); design D18 records each one. **Revision 4** addresses the open F2 and F4 findings of the [closure addendum](../../../tasks/evidence/xsyncrai-048-independent-closure-addendum.md): exact up/down domain conversion, and per-metric omission. Design D19 records both.
- **Planning review:** the [revision-4 closure addendum](../../../tasks/evidence/xsyncrai-048-independent-revision-4-closure-addendum.md) recorded planning readiness as **PASS within the stated owner-decision and interface prerequisites**. It closed F2 and F4, and no blocking finding remains. This is not implementation acceptance, an approved oracle or policy adoption. All owner decisions and interface approvals remain **pending**. The [review provenance record](../../../tasks/evidence/xsyncrai-048-rules-plan-review-provenance.md) lists the reviewed artifact identities and the post-review status and link edits.

## Why

The [043 design](../../../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md) assigns `run_checks` to 048 as a deterministic, versioned fixture catalogue. The [044 sample](../archive/2026-11-15-build-credential-free-business-graph/design.md) computes the arithmetic of one line and stubs the PO check. It has no receipt coverage, PO-line scope, duplicate registry, codes, metrics or versioned rule set. The fixture oracle exists, and a reviewed preparation traces it. Three wording conflicts in the contract still block approval of part of that oracle. The plan must therefore name these conflicts as blockers rather than settle them.

## Dependency on the unmerged preparation

This plan builds on the reviewed preparation on branch `docs/xsyncrai-048-acceptance-prep` at commit [`9691896`](https://github.com/xSyncrAI/planning/tree/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048). That branch is **not merged** into `main`, so links to it are pinned to the commit. Its [closure review](https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/independent-closure-addendum.md) recorded readiness as PASS within its stated limits. Those limits still apply: DC38 cross-path codes, anchor-document reuse, and unverified sealed compatibility.

**Tracking route (design D15).** The existing task record `tasks/xSyncrAI-048.md`, which says "OpenSpec change: None yet", exists only on the preparation branch.

1. The preparation is merged through its own separately authorized workflow. Nothing is merged by this change.
2. The merge is then verified, by ancestry, or by content equivalence if the merge was squashed.
3. Task **1.2** updates that existing record and its index row with this change's link.

Until then, the local task link to this change is **pending**. No second record is created, and no preparation evidence is copied.

## What Changes

- Add a pure, deterministic engine for all 14 checks in §10.2 of the [fixture contract v0.1](../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md), plus field and batch reference findings. It runs on one frozen context. It consumes 046's normalized fields and the link, reference-resolution and candidate states from a **proposed** 047 agreement. It does not match, allocate, explain or derive outcomes.
- Emit observations with:
  - typed payloads and an applicability basis;
  - named exact operands and collision-free issue subjects;
  - one canonical identity per shared PO-line result, independent of case requests;
  - D16 metrics, derived provenance and a versioned rule set.
- Use a single integer arithmetic route over signed coefficient/scale pairs. The only rounding is half-up on a nonnegative line product. When a derivation fails:
  - a check whose result depends on it gets `execution_state="processing_failed"` with a null result;
  - an optional metric that depends on it is omitted, and the omission is recorded.

  The diagnostic code `exact_arithmetic_failed` is a **new processing proposal under T2**, not adopted.
- Demonstrate conformance in path-separated snapshot suites:
  - CSV and controlled-PDF suites run in 048.
  - PDF-origin unit tests also run.
  - Real-provider paths are handed off by name, to 046 and 050, with no claim that they ran.
  - Gated expectations are listed per path: 33 CSV, 5 controlled-PDF and 4 real-provider.
- Propose contract and maintained-spec edits for R1, S7a and S7b, plus separate test-design proposals T1–T3. **None of these is adopted.** The contract and spec edits would go through one separate maintenance change after the owner decides.

## Capabilities

### New Capabilities

- `reconciliation-rules`: deterministic, versioned evaluation of the procure-to-pay check catalogue on one frozen analysis context, with scoped observations, exact arithmetic and evidence.

### Modified Capabilities

None. The `synthetic-fixture-expectations` edits belong to the separate contract-maintenance change named in design D14. That change is created only after the owner decides. This change cross-links to it and carries no duplicate delta.

## Impact

- **Planned code:** a new package and contract module in `agentic-workflow/src`, plus tests.
- **Unchanged:** HTTP releases, migrations, frontend, catalogues, goldens, labels, sealed material, the 044 sample and `sample-v1`.
- **Graph wiring:** belongs to 050.
- **Out of scope:**
  - S5 and G2 remain deferred.
  - Replays Q1–Q9 remain an unowned gap.
  - Outcomes remain with 039 and 050.
  - Extraction quality remains with 046.
  - Held-out evaluation remains with 064.
