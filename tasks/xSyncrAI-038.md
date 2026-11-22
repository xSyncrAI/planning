# xSyncrAI-038 — Submit immutable analysis requests

- Status: Done
- Owner: Unassigned
- Dependencies: xSyncrAI-027, xSyncrAI-036, xSyncrAI-008; see [backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-038--submit-immutable-analysis-requests).
- OpenSpec change: [`submit-immutable-analysis-requests`](../openspec/changes/archive/2026-11-19-submit-immutable-analysis-requests/proposal.md)
- Planning artifacts: [design](../openspec/changes/archive/2026-11-19-submit-immutable-analysis-requests/design.md), [requirements](../openspec/changes/archive/2026-11-19-submit-immutable-analysis-requests/specs/analysis-persistence/spec.md), [implementation checklist](../openspec/changes/archive/2026-11-19-submit-immutable-analysis-requests/tasks.md).

## Objective and decisions

Plan the explicit owner transition from finalized included normalized evidence to initial cases, frozen batch/case inputs and pending per-case deliveries in one transaction. Batch starts have durable scoped replay; deliberate case reruns have new run identities and preserve unchanged accepted freshness. The later November 19 owner-demo revision below supersedes the earlier decision to retain 033.

036 remains In Review for final acceptance; its technical prerequisite review is now recorded in xSyncrAI-036.md and establishes the case-read integration baseline. 033 is deferred for this owner-only scope. Finalization alone does not establish processing readiness: deferred PDF extraction and unsupported interpretations block start. The [mock](../mocks/README.md) informs explicit start and revision/run behavior; its immediate outcomes are simulated. Dispatch/import (039) and integrated workflow execution remain separate; the owner Start analysis control is now included in 038.

## Verification

Planning only; no code, migration, contract release or runtime verification performed. November 19, 2026: `openspec validate submit-immutable-analysis-requests --strict`, `python3 scripts/render_backlog.py --check`, `git diff --check` and local-link target checks passed. All four planning artifacts are complete. Runtime acceptance and prerequisite evidence remain pending; see the checklist. No blocking product questions remain for the planned scope.

## Next workflow

Review the archived implementation and contract candidate; perform explicit deployment only against a selected target. Dispatch/import continues through a separately authorized xSyncrAI-039 workflow. Historical apply/blocker notes below are superseded by the final verification and archive records.

## Apply prerequisite check — November 19, 2026

Apply selected `submit-immutable-analysis-requests`, schema `spec-driven`, with 0/15 tasks complete. Task 1.1 remains unchecked: [033](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-033--implement-revocation-and-owner-intake-inbox) is still To Do, has no task record, and the backend route registry (`backend/src/apis/__init__.py`) contains no client intake/submission/revocation routes. Scoped searches of backend source/tests found no client-submission/revocation runtime implementation. Therefore the required accepted-submission/revocation locking interface cannot be verified.

[027 evidence](xSyncrAI-027.md) records delivered finalization; [036 evidence](xSyncrAI-036.md) records delivered case reads but remains In Review; [008](xSyncrAI-008.md) records the delivered contract foundation. These do not satisfy missing 033. The approved design's Migration Plan step 1 and checklist task 1.1 explicitly require stopping before implementation when prerequisites are missing. No application code, migrations or contracts were changed, and no runtime tests were run. Story/task/index are Blocked; dependencies and acceptance remain unchanged. Resume this change after prerequisite delivery, or explicitly revise the plan through `xsyncrai-update` if a different scope is intended.

## Owner-only demo revision — November 19, 2026

User authorized the backlog/plan revision after dependency investigation. Removed 033 from this owner-only slice; client-origin, mixed and unclassified inputs fail closed using protected persisted origin proof. Null client metadata alone is insufficient. CSV invoice/reference inputs form the connected-demo baseline; deferred PDF extraction/import and client intake remain later work. Added the real owner batch-page Start analysis control and its acceptance checks. 039/050 must adapt application snapshots into real durable business execution and import; 042/053 provide real overview data.

This supersedes the earlier apply gate's requirement for 033. Status remains **Blocked only pending prerequisite review/evidence**, including 036 contract/delivery review; no delivery or review approval is inferred here. All implementation checkboxes remain unchecked. After those actual reviews, resume `$xsyncrai-apply xSyncrAI-038` using `submit-immutable-analysis-requests`; do not resume 033 for this demo.

Planning checks: revised change passed strict OpenSpec validation; generated backlog consistency and dependency-cycle checks passed. No application code, migrations, published contracts or runtime tests changed. Implementation and browser acceptance remain pending.

## Approved planning refinements — November 19, 2026

User approved coordinated updates to the existing proposal, design, requirements and checklist following fresh exploration. Owner-origin proof now follows batch creation and admitted occurrence/document lineage with protected attestations, tamper checks and demonstrable-only legacy backfill. Server readiness supplies approved configuration and committed submission discovery; an explicit organization-scoped setup command installs immutable versioned policy. Browser recovery retains the exact bounded command/key through refresh, uses fresh CSRF and authorized receipt discovery, and clears state on identity/organization changes. Rule IDs come from the server; browser recovery state contains no evidence or credentials.

Acceptance, dependencies, owner and Blocked status remain unchanged; 036 review remains outstanding. The earlier 033 blocker is historical and superseded. All 19 implementation tasks remain unchecked. Strict change validation, generated-backlog consistency, local-link targets and diff whitespace checks passed. No runtime acceptance or implementation is claimed.

## Technical prerequisite gate resolved — November 19, 2026

The earlier blanket prerequisite-review blockers above are superseded by this scoped technical review. See [036 fresh verification](xSyncrAI-036.md#technical-prerequisite-review-for-038--november-19-2026): 26 focused tests, current aggregate contracts and real disposable PostgreSQL HTTP acceptance passed. 027/008 already record delivered finalization/contract foundations. No missing case-read interface was identified. Final user acceptance remains separate; no prerequisite status was advanced.

Status is **To Do**, ready to resume apply's concrete interface check. New protected origin proof and explicit policy installation remain mandatory implementation tasks within 038; their current absence is not a reason to demand another prerequisite story. All 19 implementation checkboxes remain unchecked. No 038 runtime implementation, migration or browser acceptance is claimed.

## Apply resumed — November 19, 2026

Task 1.1 verified current `apis/cases.py`, OwnerRouter, normalized invoice storage, finalization and correction link-set interfaces against 036’s recorded technical review. No concrete incompatible interface found. New origin protection and policy setup are implementation tasks in 038. Current runtime implementation/verification is pending.

## Implementation and verification — November 19, 2026

Implemented owner-only batch start and rerun APIs, protected origin attestations (`app_0014`), immutable cases/revisions/context/requests and pending deliveries, explicit policy provisioning, bounded readiness/recovery metadata, and the real batch-page Start analysis control. [Deployment/API guide](../backend/ANALYSIS.md). Contract candidate **8.1.0** is additive; both consumers are synchronized and earlier releases remain unchanged. Dispatch/import, integrated reconciliation/clearance and client intake remain separate.

Passed checks:

- Backend `make check POETRY=.venv/bin/poetry`: format/lint, **424 passed**, ten existing macOS platform skips, application contracts passed.
- Frontend supported Node 24 `npm run check`: typecheck/lint, **145 passed**, contract provenance/examples checks passed. Includes seven focused analysis/recovery tests.
- Aggregate `backend/.venv/bin/python scripts/contracts.py check` and independent workflow contract checks passed.
- `database.verify_analysis_requests` passed disposable populated upgrade, demonstrable/unprovable origin adoption, empty downgrade/re-upgrade/catalog parity, immutable publication/replay/conflicts, preserved accepted freshness, 102-case pagination, client/mixed/unclassified denial, post-request injected rollback/retry, policy-selection/equal-start concurrency and correction/rerun races, and populated-history downgrade refusal. A discovered shared-authority-lock conflict was corrected and the concurrent race passed afterward.
- Existing `database.verify_cases`, `database.verify_corrections` and `database.verify_finalization` passed on separate harness-owned disposable PostgreSQL targets.
- `scripts.verify_analysis_workspace` passed real Compose/Chromium owner login, CSV upload, ClamAV validation, normalization, finalization, Start analysis, simulated response loss, API restart and receipt recovery, View cases navigation, desktop/390px layouts and deferred-PDF denial. The exact policy provisioning CLI ran successfully. Its owned environment was removed. [Screenshots](evidence/xSyncrAI-038/queued-desktop.png), [mobile](evidence/xSyncrAI-038/queued-mobile.png), [PDF blocker](evidence/xSyncrAI-038/deferred-pdf.png).

Final verification limitation: after those successful runs, the harness gained one additional rejected-case rerun assertion. Its final rerun could not start PostgreSQL (`docker run` exit 125); subsequent Docker info checks hung/returned daemon API 500. That last assertion is **not verified**, and tasks 3.2/5.1/5.3 remain unchecked pending the final complete harness run and acceptance recording. Status stays **In Progress**, not Done/In Review. No persistent developer database was migrated; no commit, push or archive occurred. The old 033/036 prerequisite blockers remain superseded.

Next: restore Docker daemon responsiveness, then resume this same change with `xsyncrai-apply` to run `backend/.venv/bin/python -m database.verify_analysis_requests`, close the remaining verification tasks, and record review readiness. Deployment separately requires the documented explicit migration and organization policy installation.

## Final verification resumed after Docker restart — November 19, 2026

The complete `backend/.venv/bin/python -m database.verify_analysis_requests` run passed after Docker restart, including the previously unverified rejected-case readiness/rerun denial assertion. All migration, origin, replay, pagination, accepted-freshness, rollback, policy-selection and correction/rerun concurrency checks passed; its disposable target was removed successfully. This resolves the Docker interruption described above. No runtime code changes were needed during this resume.

The prior backend (424 passed, ten existing macOS platform skips), frontend (145 passed), contract, case/correction/finalization and real-browser/API-restart evidence remains applicable. Acceptance maps to protected owner-origin/readiness and atomic publication checks, immutable replay/snapshot verification, client/mixed/unclassified and deferred-PDF denial, tenant/role checks, and the recorded owner browser flow/screenshots. All 19 implementation tasks are complete following final consistency checks. Status is **In Review**, Unassigned; user review and contract-candidate acceptance remain separate.

Next: review the implementation and recorded evidence. Local deployment requires explicit `app_0014` migration and organization policy setup from the analysis guide. Dispatch/import remains 039. No persistent developer database migration, commit, push or archive was performed.

## Specification sync — November 19, 2026

Under the explicit sync/archive request, merged all 12 added requirements and their scenarios into the maintained [analysis-persistence specification](../openspec/specs/analysis-persistence/spec.md), preserving its original Purpose and eight existing requirements. The change remains active at this sync checkpoint; archival follows under the same authorization. Implementation evidence and In Review status are unchanged.

## Specification archive — November 19, 2026

User explicitly requested sync and archive after the recorded implementation verification. Archived `submit-immutable-analysis-requests` as [2026-11-19-submit-immutable-analysis-requests](../openspec/changes/archive/2026-11-19-submit-immutable-analysis-requests/proposal.md), preserving all artifacts, metadata, screenshots and 19/19 completed tasks. The 12 added requirements/scenarios were synced and content-verified before archival; the CLI therefore skipped repeating the merge. The maintained analysis-persistence spec now has 20 requirements with its original Purpose/eight requirements preserved.

All 32 maintained specs passed standard validation; analysis-persistence and the change passed strict validation before relocation. The existing unrelated workspace-navigation requirement-length warning remains. Archive links, delta/main content parity, active inventory, generated backlog consistency and whitespace checks passed. Status remains **In Review**, Unassigned; contract candidate 8.1.0 acceptance and explicit local deployment remain separate. This operation changed documentation/specification organization only; runtime tests were not rerun and no commit or push occurred.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
