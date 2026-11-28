# Tasks

Acceptance scenario IDs refer to the matrix in [design](design.md). Existing maintained specs remain authoritative; specs are deliberately skipped for this tooling change.

## 1. Owned runner and fault controls

- [x] 1.1 Add the `scripts.verify_workflow_recovery` runner using owned Project lifecycle, current explicit initialization, real synthetic intake and deterministic clean/review fixtures; verify a no-fault business run reaches accepted outcomes and all resource identities belong to the run.
- [x] 1.2 Add bounded committed-state barriers, harness-local response dropping and process controls; test observed-boundary success, timeout and barrier release without introducing production fault endpoints.
- [x] 1.3 Add sanitized per-scenario JSON reports and ownership-based cleanup; test partial setup failure, interrupted execution, cleanup failure/nonzero exit and preservation of a neighboring sentinel. Document prerequisites, output and disposable-only behavior alongside the command in localdev/README.md.

## 2. Durable request and worker recovery

- [x] 2.1 Implement R01/R02 against real HTTP commits with dropped responses and API/sync restart; assert stable submissions, requests, workflow job IDs and envelope fingerprints, conflicting-key rejection and retained retry budgets. Add focused control tests and document the exercised response-loss boundaries.
- [x] 2.2 Implement R03 with a confirmed running business job and actual worker termination/restart; assert bounded recovery, replacement generation and accepted output without lost requests. Verify failure-mode accounting separately and document expected terminal outcomes.
- [x] 2.3 Implement R04 for sync, workflow and promotion owners, reusing focused lock-wait probes where appropriate; verify expired/replaced owners cannot write results, errors or progress after locks and replacement state remains intact. Add regression assertions and document which fences use focused versus process-level evidence.

## 3. Atomic outcome and stale-result safety

- [x] 3.1 Implement R05/R06 storage-before-restart and committed-promotion replay/concurrency; assert no executor rerun for stored output, one accepted effect, stable case versions/history and canonical shared checks/participants. Add focused regressions and document recovery observations.
- [x] 3.2 Implement R07 rollback injection through private test seams; assert every partial business write rolls back and the original valid retry commits once. Cover PDF interpretation rollback with the existing offline probe and document transaction boundaries.
- [x] 3.3 Implement R08/R09 with genuine owner correction while execution is held, peer-context invalidation, superseding runs and a failed unchanged rerun; verify historical late output, preserved prior outcome/freshness where applicable and a successful corrected rerun. Add assertions for revision/context/run separation and document expectations.
- [x] 3.4 Connect R10/R11 authority races and scoped execution/history reads to fresh evidence; verify policy/security/rejection guards and foreign/revoked denial. Record how current public inspection corresponds to accepted, historical, failed and outcome-pending rows.

## 4. Offline transport recovery

- [x] 4.1 Integrate R12 recorded V3/V4 and extraction probes with provider clients disabled; verify zero calls, successful extraction reuse, retained indeterminate reservations/non-redispatch and equal-import guards. Add a failing-on-provider-call check and document the limits of offline evidence.

## 5. Integrated acceptance and review evidence

- [x] 5.1 Run the documented recovery command sequentially on a fresh disposable target; require R01–R12 evidence, no silently skipped scenarios, bounded execution and successful owned cleanup. Preserve a sanitized report tied to source content and schema heads.
- [x] 5.2 Run relevant backend/workflow checks, aggregate contracts and focused sync/business/workflow/history/PDF/progress probes affected by the harness or fixes; record exact results and independently reproduce any pre-existing harness limitation without weakening migration guards.
- [x] 5.3 Validate OpenSpec, generated backlog consistency, local links and whitespace; update task/index evidence and appropriate review status without marking Done from checklist completion. Verify no retained-target changes, paid calls or unrelated story changes occurred.

## Workflow follow-up

- Maintainer reviews recovery evidence and dependency 041's review state before acceptance.
- Sync/archive only when separately requested; this tooling-only plan has no spec delta to sync.
