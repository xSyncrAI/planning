# xSyncrAI-020 — Generate repeated and adversarial exceptions

| Field | Value |
| --- | --- |
| Status | To Do (plan revised for re-review November 3, 2026; not implemented) |
| Phase / scope | Phase 2 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner / estimate | Unassigned / Unestimated |
| Dependencies | xSyncrAI-017 (Done), xSyncrAI-018 (Done), xSyncrAI-019 (Done) |
| OpenSpec change | [`generate-adversarial-fixtures`](../openspec/changes/generate-adversarial-fixtures/proposal.md) (active, planning; 0 of 22 tasks) |

## Objective

Add synthetic development fixtures for multiple blockers, partial and cumulative receipts, duplicate pairs, ambiguous identities, conflicting or injected emails, and similar-but-ineligible groups. [Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-020--generate-repeated-and-adversarial-exceptions) is maintained from JSON.

## Plan summary

Details are in the [design](../openspec/changes/generate-adversarial-fixtures/design.md) and [requirements](../openspec/changes/generate-adversarial-fixtures/specs/synthetic-adversarial-fixtures/spec.md).

- **Additive dataset `v0.2`:** 30 invoice cases, 1 file control, 8 batches, 18 computed families, 1 split lock, 4 steps, 20 assertions; 8 `auto_cleared` and 22 `awaiting_review`.
- **Rules:** existing contract v0.1 rules decide every expected result. Five gaps are in a missing-rule register, with no fixture stating an outcome for them.
- **Families and split locks:** families are computed from contract §19.1 edges. DC81 and DC82 are two families, and split lock SL1 keeps them in one split without being a family edge.
- **Emails:** content has no authority in either direction. A defined removal comparison requires identical business semantics and allows only message-dependent evidence references to change. It proves fixture consistency, not runtime or model safety.
- **Grouping:** labels record exclusions only; no group is labeled valid.
- **Preservation:** v0.1 goldens, the v0.1 manifest, held-out templates and tool, and the `v0.1-heldout-1` record are frozen by a byte check.
- **Sealed separation:** every identity class, including source record IDs, batch, occurrence, and document keys, and Message-IDs, plus vocabulary, value signatures, and dates, has a construction guarantee and a planted-violation test. No private material is read.

## Proposed defaults, pending owner approval

These come from plan review and are not approved decisions. Implementation waits for the owner's approval. Details are in [design D8](../openspec/changes/generate-adversarial-fixtures/design.md#d8-decisions-for-plan-review).

1. **P1:** no held-out additions in 020; v0.2 safety rules are development-only.
2. **P2:** a clean invoice with a hostile email stays `auto_cleared`.
3. **P3:** case-variant invoice numbers are not duplicates under limitation L3, so both are `auto_cleared` with the limitation recorded.

## Plan revisions after review (November 3, 2026)

1. **Families:** DC81 and DC82 no longer form one family, since a shared number across different confirmed suppliers is not a §19.1 edge. Families went from 17 to 18 (DF53–DF70), and split lock SL1 was added. P4 is removed, because families are now computed.
2. **Separation:** the plan now covers every identity class, with construction guarantees and planted-violation tests. A literal namespace letter was replaced with constant, non-semantic widths and lengths.
3. **Email removal:** the comparison now separates business semantics from an allow-list of message-dependent differences, and it states what it does not prove.

## Verification

Planning only. No code, catalogue, golden, or manifest was changed, and no seed was generated. No private held-out material was read.

| Check | Result |
| --- | --- |
| `openspec validate generate-adversarial-fixtures --strict` | Valid |
| `openspec validate --specs` | 19 passed, 0 failed |
| `openspec status` and `openspec list` | 4 of 4 artifacts complete; 0 of 22 tasks; one active change |
| `python3 scripts/render_backlog.py --check` | Backlog Markdown matches JSON |
| Local Markdown link and anchor check | 161 files, 513 local links, 0 issues |
| `git diff --check` | Clean |
| Inventory reconciliation | 30 cases (DC70–DC99, none missing), 18 contiguous families (DF53–DF70), 20 assertions in the design |
| Coverage matrix | "Existing" entries checked by reading the v0.1 catalogue and manifest |
| Family edges | Worked by hand from the 019 `family_components` code and contract §19.1. Not computed, because no v0.2 data exists yet; task 4.2 tests it |
| Seal inputs | No diff in the v0.1 manifest, catalogue, goldens, `templates.py`, `plan.py`, or commitments between sealing commit `9272bb4` and base `279136c` |

Implementation checks are listed in the [tasks](../openspec/changes/generate-adversarial-fixtures/tasks.md) and have not run.
