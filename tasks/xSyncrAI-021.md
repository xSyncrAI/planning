# xSyncrAI-021 — Provide seed, reset, and demo fixtures

| Field | Value |
| --- | --- |
| Status | To Do (plan awaiting owner decisions and review; not implemented) |
| Phase / scope | Phase 1 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner / estimate | Unassigned / Unestimated |
| Dependencies | xSyncrAI-007 (Done), xSyncrAI-010 (Done), xSyncrAI-017 (Done). The plan also uses xSyncrAI-011 and xSyncrAI-018 (both Done), which the backlog does not list; see O7 |
| OpenSpec change | [`demo-seed-and-reset`](../openspec/changes/demo-seed-and-reset/proposal.md) (active, 0/23 tasks) |

## Objective

Provide a repeatable local command that creates two owners and organizations with synthetic intake data, and a reset limited to the named development database. [Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-021--provide-seed-reset-and-demo-fixtures) is maintained from JSON.

## Planned approach

Details are in the [design](../openspec/changes/demo-seed-and-reset/design.md) and [requirements](../openspec/changes/demo-seed-and-reset/specs/demo-environment/spec.md).

- **Target:** a separate `xsyncrai-demo` Compose project with its own cluster, private folder, and `xsyncrai_demo` database. Each write needs a private claim, a database marker, and a matching cluster identifier. The ordinary environment still has no reset.
- **Accounts:** two owners through the real registration, Mailpit, and verification API. There is no bypass, flag, migration, or role change.
- **Persisted:** only the account rows that onboarding already writes.
- **Prepared, not submitted:** files from v0.1 DB1 (CSV path) and DB2 (PDF path) under the ignored `output/demo/`. Login, batch, upload, and case APIs do not exist yet, so no intake row is created and no end-to-end workflow is claimed.
- **Reset:** replaces only `xsyncrai_demo` after an exact confirmation, recovers from interruption, and refuses if demo evidence files exist.

## Open decisions and dependency gaps

The owner needs to answer [O1–O7](../openspec/changes/demo-seed-and-reset/design.md#owner-decisions-needed-before-implementation) before implementation. The defaults are proposals, not approvals.

- **O1 is the main question:** whether prepared files satisfy "synthetic intake data" while 012, 013, 022, 023, and 024 are To Do.
- **Handoff:** 022 must extend reset before it writes demo files, or reset will refuse.
- **Dependencies:** 011 and 018 are used but not listed in the backlog. The backlog is unchanged pending O7.

## Verification

Planning checks only, recorded November 3, 2026. No implementation test has run, and no environment was started or reset.

| Check | Result |
| --- | --- |
| `openspec validate demo-seed-and-reset --strict` | Valid |
| `openspec validate --specs --strict` | 20 passed, 0 failed |
| `openspec status --change demo-seed-and-reset` | 4/4 artifacts done; 0/23 tasks |
| `python3 scripts/render_backlog.py --check` | Backlog Markdown matches JSON; 021 stays To Do |
| Local Markdown link and anchor check (tracked and new files) | 169 files, 538 local links, 0 issues |
| `git diff --check` | Clean |
| Diff against `15bfce7` outside this change, this record, and the task index | Empty |

## Limits

- **Not implemented.** The plan's tests do not exist yet.
- **Read-only inspection.** Fixture observations came from the existing ignored `output/synthetic/v0.1/` tree. Implementation must re-prove them from a fresh build.
