# xSyncrAI-063 — Test workflow recovery and stale-result safety

| Field | Value |
| --- | --- |
| Status | In Review |
| Owner | Unassigned |
| Dependencies | [039](xSyncrAI-039.md), [045](xSyncrAI-045.md), [050](xSyncrAI-050.md): Done; [041](xSyncrAI-041.md): In Review |
| OpenSpec change | [test-workflow-recovery-safety](../openspec/changes/archive/2026-11-27-test-workflow-recovery-safety/proposal.md) |

## Objective and delivered scope

Provide repeatable recovery evidence for [063 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-063--test-workflow-recovery-and-stale-result-safety). The [design](../openspec/changes/archive/2026-11-27-test-workflow-recovery-safety/design.md) owns the R01–R12 fault matrix and authoritative state assertions; the [checklist](../openspec/changes/archive/2026-11-27-test-workflow-recovery-safety/tasks.md) owns implementation progress.

The [documented runner](../localdev/README.md#workflow-recovery-acceptance-063) uses real owner HTTP intake, deterministic CSV/EML business execution and process restarts, with focused database race/rollback probes and offline matching/PDF checks. Private request-scoped barriers and a forwarding fault proxy exist only in the uniquely owned harness override. No blocking design questions remain. Existing contracts already define the required behavior, so this tooling change skips spec deltas.

Three legacy probe assumptions were corrected: the 039 peer returns unavailable telemetry for `/progress`; the 045 and 072 empty roundtrips use `wf_0002` and `wf_0006` before current-head runtime checks. Runtime contracts and migration guards are unchanged. Dependency 041 remains In Review.

## Verification — November 27, 2026

- `backend/.venv/bin/python -m scripts.verify_workflow_recovery`: **R01–R12 passed** in one fresh run on `app_0030` / `wf_0008`. The [retained report](evidence/xSyncrAI-063/recovery-report.json) matches the current source fingerprint and original run bytes. Includes restart/replay, expired-owner fences, atomic import, correction/supersession races, failed-rerun retention, scoped reads and recorded-provider recovery. The sentinel was preserved; owned containers, volumes, networks and project images were cleaned up. No paid calls or retained-target changes occurred.
- Backend `make check POETRY=.venv/bin/poetry`: **765 passed, 10 platform skips**, lint/format and live contracts passed. `backend/.venv/bin/python scripts/contracts.py check`: aggregate independent contracts passed.
- `PYTHONPATH=.:backend backend/.venv/bin/python -m pytest localdev/tests -q`: **355 passed** before the final request-marker regression was added; the final focused `localdev/tests/test_workflow_recovery.py` suite passed **9 tests**. Socket/process checks required execution outside the restricted sandbox.
- Standalone `database.verify_sync`, workflow-interpreter `database.verify_workflow`, `database.verify_pdf_extraction` and `database.verify_pdf_analysis_requests` passed on disposable targets. The final recovery command additionally passed progress, business-pipeline and history probes plus recorded backend/workflow matching/PDF tests with provider connections denied. Changed tooling lint/format passed.

All **14/14** implementation tasks are complete. Strict OpenSpec validation, generated backlog consistency, 19 local links/anchors, source identity, artifact containment, whitespace and sole-story status-scope checks passed. Task, index and backlog agree on **In Review**, Unassigned.

## Limitations and review handoff

Workflow `make check POETRY=.venv/bin/poetry` reported **796 passed, 6 failed** in unchanged contract-consumer checks: their artifact inventory does not recognize current release `22.0.1`'s `examples/review-projection.json`. Source, tests and releases match HEAD; aggregate contracts pass. Independently, `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_analysis_requests` still fails its historical downgrade at the forward-only `app_0030` progress-history guard. Its current-head producer regression passes inside the connected probes. These baseline limitations remain visible and no retention guard was weakened.

Synthetic deterministic execution and recorded-provider checks establish recovery semantics, not live-model reliability or held-out evaluation. No maintained specs, HTTP releases, migrations or production service code were changed. Maintainer acceptance and the recorded baseline limitations remain separate from archival. No commit or push occurred.

## Sync and archive — November 27, 2026

The user explicitly requested sync and archive. CLI-resolved delta paths were empty and `skip_specs: true` was confirmed, so sync required no maintained-spec changes. All 35 maintained specs passed standard validation with existing requirement-length warnings; the change passed strict validation with 14/14 tasks complete. Archived as [2026-11-27-test-workflow-recovery-safety](../openspec/changes/archive/2026-11-27-test-workflow-recovery-safety/proposal.md), preserving metadata and recovery evidence and refreshing relocation-sensitive links. Status remains **In Review**, Unassigned; the baseline test limitations and dependency 041 review state remain unchanged. No service checks were rerun for this documentation operation, and no commit or push occurred.

Post-archive checks passed: 20 artifact/task links and anchors, 14 completed tasks, preserved metadata/evidence, active-inventory removal, backlog/task/index consistency and whitespace. Maintained-spec contents are byte-for-byte unchanged.
