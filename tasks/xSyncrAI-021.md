# xSyncrAI-021 — Provide seed, reset, and demo fixtures

| Field | Value |
| --- | --- |
| Status | To Do (owner decisions approved; revised plan submitted for independent review; implementation not authorized) |
| Phase / scope | Phase 1 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner / estimate | Unassigned / Unestimated |
| Dependencies | xSyncrAI-007, xSyncrAI-010, xSyncrAI-011, xSyncrAI-017, and xSyncrAI-018 (all Done) |
| OpenSpec change | [`demo-seed-and-reset`](../openspec/changes/demo-seed-and-reset/proposal.md) (active, 0/25 tasks) |

## Objective

Provide a repeatable local command that creates two owners and organizations with synthetic intake data, and a reset limited to the named development database. [Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-021--provide-seed-reset-and-demo-fixtures) is maintained from JSON.

## Planned approach

Details are in the [design](../openspec/changes/demo-seed-and-reset/design.md) and [requirements](../openspec/changes/demo-seed-and-reset/specs/demo-environment/spec.md).

- **Target:** a separate `xsyncrai-demo` Compose project with its own cluster, private folder, and `xsyncrai_demo` database. Each write needs a private claim, a database marker, and a matching cluster identifier, and anything absent or mismatched refuses. Reset can never target the ordinary `xsyncrai`.
- **Preflight:** setup checks dependencies, a fresh fixture build, the target, and account state before any write. Modified accounts are rejected unchanged.
- **Accounts:** two owners through the real registration, Mailpit, and verification API. There is no bypass, flag, migration, or role change.
- **Persisted:** only the account rows that onboarding already writes.
- **Prepared, not submitted:** files from v0.1 DB1 (CSV path) and DB2 (PDF path) under the ignored `output/demo/`. No intake data is persisted, and no end-to-end workflow is claimed.
- **Reset:** replaces only `xsyncrai_demo` after an exact confirmation, recovers from interruption, and refuses if demo evidence files exist.

## Approved decisions (November 3, 2026)

The owner approved [O1–O7](../openspec/changes/demo-seed-and-reset/design.md#owner-decisions), with conditions now in the design and specs. **Implementation is not authorized yet:** it follows a successful independent plan review.

- **O1:** prepared files satisfy 021's scope. Submission, staging, and reconciliation are out of scope, and nothing may claim that intake data is persisted.
- **O2:** no empty staging batches.
- **O3:** the dedicated `xsyncrai_demo`. Reset never targets the ordinary `xsyncrai`.
- **O4:** both owners verified through the existing registration and email verification flow.
- **O5:** random environment-specific passwords, stored privately, never committed or logged.
- **O6:** v0.1 DB1 CSV and DB2 PDF, subject to verification from a fresh build.
- **O7:** 011 and 018 added to the backlog.
  - **011** provides the verification routes and mail delivery that O4 requires.
  - **018** renders DB1's EML files and DB2's PDF, and writes the plans that are copied.

The backlog's acceptance text is unchanged. For this story, "synthetic intake data" means prepared input files, as O1 records.

## Handoffs

- **022:** must extend reset [as the design requires](../openspec/changes/demo-seed-and-reset/design.md#handoff-to-022) before any story writes a demo file. Until then, reset refuses.
- **012, 013, 022–024, and 065:** decide how prepared files are later submitted through real routes.

## Verification

Planning checks for the revised plan, recorded November 3, 2026. No implementation test has run, and no environment was started or reset.

| Check | Result |
| --- | --- |
| `openspec validate demo-seed-and-reset --strict` | Valid |
| `openspec validate --specs --strict` | 20 passed, 0 failed |
| `openspec status --change demo-seed-and-reset` | 4/4 artifacts done; 0/25 tasks |
| `python3 scripts/render_backlog.py --check` | Backlog Markdown matches JSON; 021 stays To Do |
| Local Markdown link and anchor check (tracked and new files) | 169 files, 540 local links, 0 issues |
| `git diff --check` | Clean |
| Diff against `15bfce7` outside this change, this record, the task index, and the backlog dependency lines | Empty |

## Limits

- **Not implemented or independently reviewed.** The plan's tests do not exist yet, and the revised plan is awaiting review.
- **Read-only inspection.** Fixture observations came from the existing ignored `output/synthetic/v0.1/` tree. Implementation must re-prove them from a fresh build.
