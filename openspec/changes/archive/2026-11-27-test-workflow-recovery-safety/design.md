# Design

## Context

See [proposal](proposal.md) for motivation and story mapping. `backend/src/sync_worker.py` separates dispatch, transport storage and promotion; `backend/SYNC.md` documents independent leases and retry budgets. `database/verify_sync.py` simulates lost HTTP acceptance; `database/verify_business_pipeline.py::promotion_races` covers real business output and guarded promotion. `localdev/workflow_smoke.py` restarts real processes but submits skeleton jobs. `scripts/verify_business_workspace.py` supplies the owned Compose, synthetic owner and genuine intake pattern. These are complementary evidence, not interchangeable acceptance.

Current maintained analysis-persistence, case-corrections and case-inspection contracts already require durable replay, atomic promotion and historical late output. Dependency 041's task records a pre-existing standalone analysis-request harness downgrade failure caused by an invitation-history guard; preserve that limitation and do not weaken migration protection to obtain a green run.

## Goals / Non-Goals

**Goals:** make fault timing reproducible, prove durable identities and business effects separately, and obtain a fresh attributable report against the checked-out code. All acceptance data and processes belong to disposable targets.

**Non-Goals:** node checkpoints, unbounded retries, new recovery policies, UI redesign, held-out quality scores, paid-provider acceptance, retained-target deployment or changing prerequisite review status. Workflow execution may repeat within its existing limits; accepted business effects must remain idempotent.

## Decisions

### 1. Use one owned acceptance runner with layered evidence

Add `scripts/verify_workflow_recovery.py`, invoked as `backend/.venv/bin/python -m scripts.verify_workflow_recovery` from the checkout root. Reuse the Project lifecycle from `scripts/verify_demo.py` and the genuine intake/policy setup pattern from 050. Create unique project names, volumes, profiles and ports; initialize current migrations explicitly. Run scenarios sequentially with fresh batches, retaining each prior state as an assertion baseline. Use restricted service credentials for business operations and admin access only for owned fixture/fault setup and invariant inspection.

The primary acceptance uses real owner HTTP commands, application/workflow HTTP services and separately running sync/workflow workers. A harness-local forwarding proxy can drop a response after a real downstream commit without replacing the workflow executor. Focused database probes supplement process-level acceptance for lock-wait expiry and transaction rollback. Existing tests alone or a synthetic contract peer cannot stand in for real business recovery.

Alternative: merely aggregate historical probes. Rejected because this cannot prove the current business path survives the same interruption across services.

### 2. Establish faults at observed durable boundaries

Use bounded polling of committed rows, request identities and lifecycle observations, together with harness-controlled proxy barriers and process signals. Install test-only transaction barriers through existing injection/monkeypatch patterns in focused probes when needed. Do not expose production fault endpoints or add ordinary startup behavior. Hold a stage before killing its worker rather than relying on sleep duration. Every barrier has a deadline and releases during cleanup.

For lease tests, modify only owned fixture expiry using database clock semantics; acquire a replacement generation and explicitly attempt writes with the old token. Cover dispatch, workflow completion, promotion and post-lock expiry. Restart actual processes for process-recovery assertions; reconstructing a worker object is supplemental evidence only.

Alternative: arbitrary sleeps or globally shortening leases. Rejected because timing and production configuration changes obscure which failure was exercised.

### 3. Acceptance matrix and authoritative oracles

| ID | Controlled boundary | Required assertions |
| --- | --- | --- |
| R01 | Initial Start commits, HTTP response dropped; application API restarted | Same authorized key/body returns the same submission/request IDs; changed body conflicts; no duplicate initial cases, revisions or requests |
| R02 | Workflow enqueue commits, acceptance response dropped; sync and workflow API restarted | Retry retains exact envelope/request fingerprints, resolves one workflow job and reaches terminal disposition without resetting attempt budgets |
| R03 | Workflow worker killed while holding a running business job | Durable request remains discoverable; bounded lease recovery advances generation and finishes or records an allowed terminal failure; no lost job or fabricated success |
| R04 | Old sync/executor/promoter resumes after expiry or replacement, including expiry while blocked on a row lock | All old-owner state/result/error/progress writes fail; replacement state and attempt accounting remain authoritative |
| R05 | Transport result commits before promotion; sync killed/restarted | Stored result is promoted without workflow re-execution; one accepted pointer, case transition and acceptance-history effect |
| R06 | Promotion commits but acknowledgement is lost; concurrent/equal retries | Same result/receipt, unchanged case version on replay, stable shared-check identity/participants and no duplicate history |
| R07 | Import/promotion fails after partial writes before commit | Accepted pointer, checks, interpretation/history and version are unchanged; original valid retry commits all effects once |
| R08 | Real owner material correction while old execution is held; then release old output | Edited revision/context remain current; affected peers retain stale/pending semantics; old result is historical and cannot restore clearance; explicit corrected rerun can accept current output |
| R09 | New active run supersedes an old run; unchanged rerun later fails | Old output cannot replace the newer active result; failed unchanged rerun preserves prior accepted outcome/freshness; separate run identities and historical results remain inspectable |
| R10 | Current policy/security authority or rejection changes before promotion | Existing guarded probes establish refusal/historical disposition without clearing stale state, reopening rejection or accepting invalid evidence |
| R11 | APIs restart or owner returns after worker recovery | Scoped execution, case and history reads agree with stored dispositions; foreign/revoked readers receive no run metadata; completion does not imply acceptance |
| R12 | Offline matching/PDF recorded-result recovery | Replay makes zero provider calls; completed extraction is reused, indeterminate dispatched calls retain reservations and are not redispatched, correction/import rollback and equal replay guards hold |

Record before/after request/job IDs, canonical fingerprints, lease generations, attempt counts, result disposition, accepted pointer, revision/context, case version and scoped history/check counts. Count canonical shared findings within their snapshot/rule scope separately from request-specific projections. Terminal bounded failures are expected only in explicitly designated failure scenarios; successful recovery scenarios require actual current accepted results. Use clean and review-required multi-case fixtures so results cannot be satisfied by a hard-coded all-pass outcome. Raw evidence and evaluation answers never enter reports.

### 4. Reuse provider regressions without live calls

R12 uses the recorded V3/V4 fixtures and probes in `database/verify_history.py`, `database/verify_pdf_extraction.py`, `database/verify_pdf_analysis_requests.py` and matching replay coverage. Disable external provider networking and use clients that fail if invoked. This checks recovery semantics on maintained transports; it does not promise live-model reliability or broaden 063 into 064. No provider key is required.

### 5. Report failures and cleanup as part of acceptance

Write `output/workflow-recovery/<run-id>.json` with source revision/dirty-state identity, schema heads, scenario status, exercised boundary, bounded observations, timings, limitations and cleanup outcome. Fingerprint relevant dirty source content so an uncommitted checkout is distinguishable. Never store credentials, raw envelopes, private paths, tokens or provider transcripts. Missing prerequisites or scenarios are explicit failures/incomplete runs, never silent passes. Emit the partial report on failure and return nonzero on assertion, timeout or cleanup failure.

Capture a neighboring owned sentinel database/volume fingerprint before and after the run. Cleanup removes only resources named in the run's ownership manifest and leaves that sentinel unchanged until its own teardown. Preserve sanitized report artifacts; sanitize service logs before retaining them. Test cleanup after initialization failure, interrupted scenarios and failed barrier release. Reports are evidence for maintainer review, not an automatic Done transition.

## Risks / Trade-offs

- Slow image builds/scanning and resource contention → finite phase deadlines, one acceptance target at a time, separate setup and recovery timing, actionable timeout observations.
- Flaky process-kill timing → confirm committed boundary and blocked work before killing; fail if the intended interruption was not observed.
- Excessive duplicated harness logic → share lifecycle and small fault helpers, retaining independent business-state assertions.
- Existing migration harness limitation → report exact reproduction and use supported fresh-target initialization; do not delete protected history or suppress failures.
- Runtime defect discovered → first add the failing invariant, then make the smallest contract-preserving correction during apply. Contract/data-model changes require revising this plan before implementation.

## Migration Plan

No schema or HTTP contract change is planned. Initialize only disposable targets at current heads; startup never migrates retained targets. Add the documented command and focused tests, execute the matrix and linked relevant probes, then review the report. Rollback is removing/disabling the harness; populated business history remains untouched.

## Open Questions

None blocks implementation. Exact private barrier locations and scenario timeouts may be tuned during apply while preserving the observed boundaries, matrix and existing runtime limits.
