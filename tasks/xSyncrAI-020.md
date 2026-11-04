# xSyncrAI-020 — Generate repeated and adversarial exceptions

| Field | Value |
| --- | --- |
| Status | To Do (plan proposed for review November 3, 2026; not implemented) |
| Phase / scope | Phase 2 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner / estimate | Unassigned / Unestimated |
| Dependencies | xSyncrAI-017 (Done), xSyncrAI-018 (Done), xSyncrAI-019 (Done) |
| OpenSpec change | [`generate-adversarial-fixtures`](../openspec/changes/generate-adversarial-fixtures/proposal.md) (active, planning; 0 of 20 tasks) |

## Objective

Add synthetic development fixtures for multiple blockers, partial and cumulative receipts, duplicate pairs, ambiguous identities, conflicting or injected emails, and similar-but-ineligible groups. [Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-020--generate-repeated-and-adversarial-exceptions) is maintained from JSON.

## Plan summary

Details are in the [design](../openspec/changes/generate-adversarial-fixtures/design.md) and [requirements](../openspec/changes/generate-adversarial-fixtures/specs/synthetic-adversarial-fixtures/spec.md).

- **Additive dataset `v0.2`:** 30 invoice cases, 1 file control, 8 batches, 17 families, 4 steps, 20 assertions; 8 `auto_cleared` and 22 `awaiting_review`.
- **Rules:** existing contract v0.1 rules decide every expected result. Five gaps are in a missing-rule register, with no fixture stating an outcome for them.
- **Emails:** content has no authority in either direction, verified by removing each message.
- **Grouping:** labels record exclusions only; no group is labeled valid.
- **Preservation:** v0.1 goldens, the v0.1 manifest, held-out templates and tool, and the `v0.1-heldout-1` record are frozen by a byte check.
- **Sealed separation:** identifier namespace, vocabulary, unit prices, and dates are disjoint from public held-out forms, so no private material is read.

## Decisions to confirm at plan review

Defaults are in [design D8](../openspec/changes/generate-adversarial-fixtures/design.md#d8-decisions-for-plan-review).

1. **P1:** no held-out additions in 020; v0.2 safety rules are development-only.
2. **P2:** a clean invoice with a hostile email stays `auto_cleared`.
3. **P3:** case-variant invoice numbers are not duplicates under limitation L3, so both are `auto_cleared` with the limitation recorded.
4. **P4:** family assignment of the designed control pairs and the lookalike set.

## Verification

Planning only. No code, catalogue, golden, or manifest was changed, and no seed was generated. No private held-out material was read.

| Check | Result |
| --- | --- |
| `openspec validate generate-adversarial-fixtures --strict` | Valid |
| `openspec validate --specs` | 19 passed, 0 failed |
| `openspec status` and `openspec list` | 4 of 4 artifacts complete; 0 of 20 tasks; one active change |
| `python3 scripts/render_backlog.py --check` | Backlog Markdown matches JSON |
| Local Markdown link and anchor check | 161 files, 512 local links, 0 issues |
| `git diff --check` | Clean |
| Inventory reconciliation | 30 cases (DC70–DC99, none missing), 17 families, 20 assertions in the design |
| Coverage matrix | "Existing" entries checked by reading the v0.1 catalogue and manifest |
| Seal inputs | No diff in the v0.1 manifest, catalogue, goldens, `templates.py`, `plan.py`, or commitments between sealing commit `9272bb4` and base `279136c` |

Implementation checks are listed in the [tasks](../openspec/changes/generate-adversarial-fixtures/tasks.md) and have not run.
