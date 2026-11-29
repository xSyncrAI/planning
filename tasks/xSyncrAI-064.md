# xSyncrAI-064 — Run held-out reconciliation and AI evaluation

| Field | Value |
| --- | --- |
| Status | In Progress (development evaluator verification) |
| Owner | Unassigned |
| Dependencies | xSyncrAI-019, xSyncrAI-020, xSyncrAI-042, xSyncrAI-046–050, xSyncrAI-059 |
| OpenSpec change | [run-heldout-reconciliation-evaluation](../openspec/changes/run-heldout-reconciliation-evaluation/proposal.md) |

Measure real application behavior against the existing sealed synthetic cohort under [backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-064--run-held-out-reconciliation-and-ai-evaluation). The [design](../openspec/changes/run-heldout-reconciliation-evaluation/design.md), [requirements](../openspec/changes/run-heldout-reconciliation-evaluation/specs/synthetic-dataset-evaluation/spec.md) and [checklist](../openspec/changes/run-heldout-reconciliation-evaluation/tasks.md) own the detailed plan. Current authoritative progress: **15/25 tasks complete** (OpenSpec inventory, 2026-11-29). Harness implementation does not complete independent measurement.

## Confirmed scope and limitations

- The owner approved retaining development AS08/AS09 as unavailable (`supplier_confirmation_required`). Current confirmation requires an invoice supplier ID matching the target; this fixture intentionally lacks that ID. The sealed templates contain the same operation, so genuine held-out acceptance stays pending a separate production capability.
- The owner also approved retaining AS10, AS11–AS13, AS15–AS16 and deferred DC69 as unavailable (`batch_amendment_required`). The current API rejects later uploads into finalized batches. Other supported actions remain required.
- Controlled PDF injection, correction and rerun executed through real interfaces. Source-support validation rejected the misread, and the rerun stayed `awaiting_review` rather than the fixture's expected auto-clear. Preserve this measured defect; execution success is not recovery correctness.
- Keep native limits unchanged. Oversized PDF batches and invalid/header-only reference CSVs remain failures. Independent path groups/replays now restore an evidence-free, harness-owned database baseline and recreate its input volumes, retaining tenant/configuration identity while respecting the twenty-attempt quarantine bound.
- Earlier full attempts were incomplete: trace-collection overhead, resource pressure (Docker has 4 GB), a scanner OOM and exhausted quarantine slots exposed harness limitations. They are retained privately and are not successful rehearsal evidence. Trace selection, partial-timeout accounting and baseline partition isolation have been corrected; full v0.1/v0.2 verification is in progress.

## Verification

- `synthetic/.venv/bin/python -m pytest synthetic/evaluation/tests -q`: 53 passed (guards, disposable seals, freeze/resume, reservations, identity/pagination, timeout partitions, scoring and explanation JSON preservation).
- `PYTHONPATH=backend:. backend/.venv/bin/python -m pytest backend/tests/test_evaluator_client.py backend/tests/test_evaluator_export.py -q`: 9 passed (private/redacted diagnostics, bounded same-URL reads, authority-denial handling, strict export, failure denominators and setup/replay counting).
- `backend/.venv/bin/python -m scripts.verify_evaluator_environment`: passed baseline restore with stable tenant identity, same-partition resume, real runtime-role label denial, mount/environment canaries and cleanup preserving a neighboring volume.
- `backend/.venv/bin/python -m scripts.verify_evaluator_initial --probes`: passed real CSV/PDF intake and promotion, all four reliability probes and no redispatch on resume. Transient extraction retried once; exhaustion remained a failure; unaffected CSV work and deterministic explanation fallback were preserved.
- Focused `--actions --probes` exercised controlled correction/rerun and approved unavailable steps; the current all-probe success above supersedes an earlier incomplete probe attempt.
- Existing 059 regression `PYTHONPATH=backend:. backend/.venv/bin/python -m database.verify_evaluation_publication` passed immutable retry/conflict, restricted roles, access/revocation, pagination and slicing. Integrated evaluator publication and browser verification remain pending the full rehearsal.
- Frontend production build, Ruff, OpenSpec validation, backlog generation check and local documentation links passed. Recheck final formatting and evidence before review.

## Owner-held-out work remains pending

No paid provider request or real sealed-root inspection occurred. 059 remains In Review; other declared dependencies were Done at planning. The owner must resolve held-out supplier-confirmation readiness, attest continued independence, supply exact live model/prices/limits and a positive ceiling, verify the existing real seal, and operate the genuine run before measured independent publication can satisfy this story. See the [operator guide](../synthetic/evaluation/README.md). No commit, push, archive or main-spec sync is authorized by this apply operation.

## Spec sync and archive assessment — 2026-11-29

The owner separately requested sync and archive. Synced all eight added evaluator
requirements from `run-heldout-reconciliation-evaluation` into the maintained
[synthetic-dataset-evaluation specification](../openspec/specs/synthetic-dataset-evaluation/spec.md),
preserving its Purpose and all 15 existing requirements. Verified every selected
delta block is present in canonical main-spec form. `openspec validate --specs`
passed all 37 specifications (existing long-description warnings remain in two
unrelated capabilities). Strict change validation and backlog generation checks
passed. This documentation sync does not assert implementation or measurement
completion.

All planning artifacts are complete, but CLI task counts are **15/25**, with ten
unchecked tasks: 1.4, 3.1, 5.1, 5.3, 5.4 and 6.1–6.5. These include completed
development rehearsal evidence, export/publication verification, and genuine
owner-held-out freeze, execution and publication. Archive remains pending explicit
confirmation to archive with these incomplete tasks under the archive workflow.
The change remains active and the backlog/task status remains In Progress.
Demo CSV testing and the separate large-CSV application change do not satisfy
this story's independent evaluation requirements. No held-out run was started,
no private labels were inspected, and no commit or push was performed.
