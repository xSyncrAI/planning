# xSyncrAI-047 — Implement exact-first matching and ambiguity handling

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-017 (Done), xSyncrAI-024 (In Review), xSyncrAI-043 (Done), xSyncrAI-046 (Done) |
| OpenSpec change | [implement-exact-first-matching](../openspec/changes/implement-exact-first-matching/proposal.md) |

## Objective and confirmed scope

Deliver the [047 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-047--implement-exact-first-matching-and-ambiguity-handling). On November 17, 2026, the user accepted the exploration recommendations: a separately runnable deterministic matching slice consuming verified 046 output and frozen reference context, with a bounded optional suggestion interface and offline tests; no live AI calls. Matching preserves unresolved identity, source lineage and conservative candidate completeness, with production eligibility false.

The [design](../openspec/changes/implement-exact-first-matching/design.md), [spec delta](../openspec/changes/implement-exact-first-matching/specs/bounded-business-analysis/spec.md) and [implementation checklist](../openspec/changes/implement-exact-first-matching/tasks.md) own the detailed decisions and verification plan. Supplied reviewer confirmations are consumed with lineage; their creation/persistence and current production authority remain outside this slice. Reconciliation is 048, explanations 049, and application import/durable processing remain their owning stories. No blocking design questions remain; local resource bounds are enforced defaults. The outstanding 024 review remains unchanged.

## Verification and limitations

Planning completed November 17, 2026; the user authorized implementation November 18. Delivered the separate compiled `matching-v1` graph and bounded command, evidence/correction replay, exact supplier/PO/line links, logical reference deduplication/conflicts, receipt associations, conservative candidates and supplied reviewer lineage. Optional suggestions remain unconfirmed; no live provider was added. See the [service walkthrough](../agentic-workflow/README.md#exact-first-matching-047).

Checks passed November 18, 2026:

- Workflow `make check POETRY=.venv/bin/poetry`: **249 tests passed**, including **56 matching tests**; Ruff format/lint and pinned workflow contract checks passed.
- Root `backend/.venv/bin/python scripts/contracts.py check`: independent exporters, releases and consumer provenance passed; released HTTP contracts unchanged.
- Existing diagnostic, business skeleton and normalized extraction commands exited zero; the skeleton retained three credential-free stub attempts. All four matching walkthroughs exited zero with no matching attempts and false production eligibility: exact (three confirmed links), ambiguity (two confirmed, line unresolved), conflicting receipts (exact links survive; receipt completeness false), and supplied reviewer confirmation (three confirmed links; original extraction finding retained).
- Offline Linux/Docker matching probe: three PDF snapshots replayed with zero matching model calls; modified values rejected. The inherited isolated parser cleanup/resource boundary remains unchanged. Host PDF parsing is explicitly unsupported; use Linux/Docker.
- Strict OpenSpec validation and backlog consistency passed. All 155 local Markdown links/anchors and scoped whitespace checks passed. Backlog comparison with HEAD confirms only 047 changed, from To Do to In Review; task/index agree and external service/released contract paths are unchanged.

The local producer supplies completeness and reviewer authority assertions; this command does not authenticate current application permissions. Receipt completeness is conservative across the supplied context, with conflict provenance and potential PO keys retained. No quantity sums, receipt allocation, reconciliation outcomes, production clearance, durable jobs, application import or payment actions are delivered. Original extraction findings remain inspectable even after a supplied reviewer identity confirmation. No live AI calls or paid evaluation occurred. Dependency 024 remains In Review. User acceptance is pending; no commit, push, specification sync or archive performed.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
