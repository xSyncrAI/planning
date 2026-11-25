# xSyncrAI-041 — Implement reruns and case history APIs

| Field | Value |
| --- | --- |
| Status | In Review |
| Owner | Unassigned |
| Dependencies | [037](xSyncrAI-037.md), [038](xSyncrAI-038.md), [039](xSyncrAI-039.md) — Done; [040](xSyncrAI-040.md) — In Review |
| OpenSpec change | [implement-case-run-history](../openspec/changes/archive/2026-11-24-implement-case-run-history/proposal.md) |

## Objective and confirmed scope

Plan the remaining [041 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-041--implement-reruns-and-case-history-apis): discover retained revisions and logical runs, inspect run-bound inputs/findings and preserve decision applicability history. On November 24, 2026 the user accepted the exploration recommendations and requested this proposal. Reuse 037 historical revision detail, corrections/link operations, 038/039 reruns and 040 semantic resolution policy; do not duplicate their mutation APIs.

The [design](../openspec/changes/archive/2026-11-24-implement-case-run-history/design.md), [delta](../openspec/changes/archive/2026-11-24-implement-case-run-history/specs/case-inspection/spec.md) and [implementation checklist](../openspec/changes/archive/2026-11-24-implement-case-run-history/tasks.md) own the detailed plan. Newly associated evidence is eligible evidence already included in the finalized batch; later uploads/amendments remain separate. Corrections and explicit reruns remain separate commands. Acceptance applicability is recorded atomically for future accepted runs; legacy missing proof stays unknown. No blocking product questions remain within this boundary.

Experience reference: [Harbor Packaging correction/rerun and Case history walkthrough](../mocks/README.md#review-workflow-update-walkthrough), with distinct Input revision and Analysis run in the [mock](../mocks/index.html). Browser history viewers and Save & rerun remain 058. No automatic rerun, new upload authority, model call or payment authority is introduced.

## Verification and limitations

Planning only: all four schema-required artifacts are complete with 14 unchecked implementation tasks. `openspec validate implement-case-run-history --strict`, `python3 scripts/render_backlog.py --check`, 21 local links/anchors, artifact containment, new-file whitespace and `git diff --check` passed. Backlog JSON is unchanged; task/index retain To Do and Unassigned.

All implementation checks are pending. 040's independent implementation/contract review and explicit app_0028 deployment remain pending; apply verifies concrete interfaces without changing prerequisite status. No runtime code, released contracts, maintained specs or retained databases were changed by this proposal. No runtime tests or paid provider calls were run, and no commit, push, sync or archive occurred.

## Next workflow

Review the archived implementation and contract candidate; explicitly deploy app_0029 only to an authorized selected target. The planning/apply records below retain their historical context.

## Apply started — November 24, 2026

Concrete correction/revision, rerun/submission, sync storage and decision interfaces match the approved design. Baseline is app_0028 and contract candidate 18.1.0; 037/038/039 stay Done and 040 stays In Review. The forward migration and additive candidate will be allocated from those baselines. No retained database was migrated.

## Delivery and verification — November 24, 2026

Implemented revision/run discovery, selected-run submitted/effective inputs, historical checks/explanations/citations/participants, exact JSON fragments and recorded-versus-current resolution applicability. Existing correction, revision-detail, rerun and decision commands retain their contracts. Forward application migration app_0029 records acceptance observations atomically through the canonical acceptance event, with tenant RLS, immutable rows and narrow read helpers. Missing legacy acceptance proof remains unknown. See [API/deployment guide](../backend/CASES.md#revision-and-run-history-041) and [candidate 18.2.0](../backend/contracts/releases/18.2.0/migration-plan.md).

Executed checks:

- Backend `make check POETRY=.venv/bin/poetry` passed format/lint, **697 passed, 10 skipped**, and live contract validation. Expanded focused history suite subsequently passed **31 tests**, including six recorded V2/V3/V4 fixtures, stored-unpromoted results, availability/corruption guards and exact multi-fragment Unicode/decimal/null reconstruction. Linux-only skips remain separate from disposable database acceptance.
- `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_history` passed on harness-owned PostgreSQL 18.6 with real owner HTTP and deterministic workflow processing: populated prior-head preservation, catalog parity, empty migration roundtrip, retained downgrade refusal, initial/corrected revisions, scoped decisions and unchanged/changed reruns, historical findings, exact source fragments, revoked membership and reviewer/viewer access, restricted-role isolation, malformed queries, missing capability, stale fragment fencing and injected acceptance-observation rollback with original-claim retry. All harness resources were cleaned up.
- Existing `database.verify_corrections` and `database.verify_decisions` passed on independent disposable targets. The 038 runtime request suite also passed inside 041 and 040. Standalone `database.verify_analysis_requests` cannot finish its early empty downgrade: the older app_0016 invitation-history guard refuses its populated adoption fixtures. The identical failure was reproduced with head pinned to pre-041 app_0028; no guard was weakened or fixture history deleted.
- Workflow `make check POETRY=.venv/bin/poetry`: format/lint, **792 passed**, independent consumer validation passed. Consumer manifest handling now recognizes the existing 040 decision-example artifact and the new history examples; older-version fixtures remove artifacts unavailable in those versions.
- Frontend typecheck/lint passed (existing React ref warnings remain); `npm run test -- --maxWorkers=2`: **463 passed**; `npm run contracts:check`: all four consumer tests passed. Default concurrent runs initially timed out in existing account/correction UI tests; limiting test workers passed without UI changes. No browser viewer delivery is claimed.
- Aggregate `backend/.venv/bin/python scripts/contracts.py check` passed. Additive candidate **18.2.0** includes 12 executable history examples and synchronized consumers. Prior published release bytes remain unchanged. Candidate review and explicit retained-target deployment remain pending.

No paid provider calls, runtime evaluation labels, retained-target migrations, commit, push, sync or archive occurred. The isolated `database.verify_business_pipeline` regression passed stored-result recovery, concurrent/idempotent promotion, lost/expired ownership, unchanged failure retention, policy/security/correction/rejection fences and a real corrected rerun. Initial concurrent database runs exceeded processing deadlines; isolated reruns passed. Browser viewers remain 058; later-upload batch amendments require separate design. Prerequisite 040 remains In Review.

All **14/14** implementation tasks are complete. Strict OpenSpec validation, generated backlog consistency, 23 task/change links and anchors, artifact containment, prior-release immutability and whitespace checks passed. Status is **In Review**, Unassigned; next step is independent implementation/contract review and explicit app_0029 deployment when authorized. No archive or specification sync is implied.

## Specification sync — November 24, 2026

Under the explicit sync/archive request, added all six requirements and 22 scenarios to maintained [case-inspection](../openspec/specs/case-inspection/spec.md). Exact delta comparison and preserved original-spec/Purpose checks passed. All 35 maintained specs passed standard validation; case-inspection and the change passed strict validation. Existing unrelated requirement-length warnings remain in analysis-persistence and synthetic-heldout-sealing. Status remains In Review; contract review and retained-target deployment are unchanged. The active change remained in place for this sync checkpoint.

## Archive — November 24, 2026

Archived `implement-case-run-history` as [2026-11-24-implement-case-run-history](../openspec/changes/archive/2026-11-24-implement-case-run-history/proposal.md) under the user’s explicit authorization. All four artifacts and 14/14 implementation tasks were complete; the six-requirement delta already matched the maintained specification exactly. Preserved metadata, implementation evidence and archived artifacts, and refreshed relocation-sensitive links. Status remains In Review, Unassigned; independent implementation/18.2.0 contract review and explicit app_0029 retained-target deployment remain pending. Archival grants no separate contract approval. No runtime code or released contract bytes changed, and no service tests were rerun for this documentation operation. No commit or push occurred.

Post-archive exact spec/Purpose comparison, 25 archive/task local links and anchors, 14 completed checkboxes, active-inventory removal, backlog/task/index consistency and whitespace checks passed.
