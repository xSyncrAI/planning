# xSyncrAI-074 — Show durable batch progress with an animated stage carousel

| Field | Value |
| --- | --- |
| Status | Done — user verified live transitions; synced and archived 2026-11-25 |
| Owner | Unassigned |
| Priority / scope | P1 / Core — scheduling not yet estimated |
| Dependencies | xSyncrAI-038, xSyncrAI-039, xSyncrAI-045, xSyncrAI-050, xSyncrAI-054, xSyncrAI-073 |
| OpenSpec change | [show-durable-batch-progress](../openspec/changes/archive/2026-11-25-show-durable-batch-progress/proposal.md) |

## Objective and confirmed reference

Captured November 22, 2026 at the user's request to translate the mock revisions into actual-application work. The [backlog JSON](../docs/delivery/xSyncrAI-MVP1-Backlog.json) owns acceptance criteria; generated [Markdown](../docs/delivery/xSyncrAI-MVP1-Backlog.md) carries the same story.

Mock reference: [interactive mock](../mocks/index.html) and [walkthrough](../mocks/README.md). Relevant flow: New batch animated processing dialog; centered five-icon carousel, explanatory text, floating tinted cards and View progress banner.

## Scope and integration boundaries

Reuse delivered job/dispatch infrastructure. The [design](../openspec/changes/archive/2026-11-25-show-durable-batch-progress/design.md) defines versioned scoped progress, fenced observations, separate file/request cohorts and reload discovery. All five carousel stages remain; center the earliest unfinished batch stage, including queued peers and explain concurrent activity. Confirmed completed stages, including prior intake, are visited in order and labeled complete. Fixed two-invoice outcomes and timing in the mock are simulation mechanics. Missing telemetry displays unavailable/pending rather than manufactured progress.

November 25 proposal: user accepted the exploration recommendations. [Analysis progress requirements](../openspec/changes/archive/2026-11-25-show-durable-batch-progress/specs/analysis-persistence/spec.md), [workspace requirements](../openspec/changes/archive/2026-11-25-show-durable-batch-progress/specs/owner-intake-workspace/spec.md) and [implementation checklist](../openspec/changes/archive/2026-11-25-show-durable-batch-progress/tasks.md) own the detailed plan. No blocking product questions remain; implementation and acceptance evidence are recorded below.

Delivered integration points: [application progress contract](../backend/ANALYSIS.md#durable-stage-progress-074), [worker telemetry](../agentic-workflow/PIPELINE.md#observational-stage-telemetry-074), [migration verification](../database/README.md#durable-stage-progress-074) and the authenticated workspace controller/carousel.

## Delivery and verification (November 25)

Implemented versioned, authorized progress inspection/discovery; fenced ordered stage snapshots and sync projections; separate file/request cohorts; actual readiness, extraction, matching, reconciliation and application disposition; bounded reconnecting workspace polling; all five animated stages, background browsing and reload recovery. Closing/reopening does not resubmit work. Terminal reopening refreshes later supersession. Existing immutable envelopes, skeleton behavior and business/payment authority remain unchanged.

- Workflow: `agentic-workflow/.venv/bin/python -m pytest agentic-workflow/tests -q` — **801 passed**. CSV/EML instrumentation and malformed/out-of-order frames are covered. The network-disabled Linux `tests.extraction.linux_broker_probe` passed real isolated PDF worker/proxy/supervisor progress, cached replay, outage and unchanged mock dispatch accounting; **zero paid calls**.
- Backend: full `backend/tests` run recorded **704 passed, 10 skipped**, with five local-TCP scanner tests denied by the sandbox. Rerunning `backend/tests/test_evidence_validation.py -q` outside it passed **38 tests, 5 skipped**, resolving those five denials. Focused progress/contract/sync regression: **19 passed**.
- `backend/.venv/bin/python -m database.verify_progress` passed disposable migrations/catalogs, runtime grants, duplicate/old sequencing, lock-wait lease expiry, scoped reads/discovery, capacity rollback and a 1,000-request metadata cohort across ten 100-row pages. `database.verify_business_pipeline` passed real authenticated worker HTTP → sync projection → accepted outcomes plus correction/rejection/promotion recovery races.
- Frontend: typecheck, lint and production build passed. `npm --prefix frontend run test -- --testTimeout=15000` — **473 passed** across 27 files, including terminal reopening and ten dedicated progress tests. Existing case-workspace lint warnings and the existing large-bundle warning remain; no new progress lint warnings.
- Production-build [browser results](evidence/xSyncrAI-074/browser-results.json) and fourteen [desktop/narrow captures](evidence/xSyncrAI-074/) cover all stages, keyboard dismissal/focus, background navigation, reload, reconnect, stalled/partial-failure states and reduced motion. [Desktop](evidence/xSyncrAI-074/reconciliation-1440.png) and [390-pixel](evidence/xSyncrAI-074/matching-390.png) layouts were visually inspected. Browser observations are synthetic API fixtures, separately from real backend/workflow acceptance.
- Ruff formatting/lint, aggregate contract/consumer checks, strict OpenSpec validation and diff checks passed. Current immutable HTTP candidate is **19.0.0**; its [migration note](../backend/contracts/migrations/19.0.0-progress-discovery.md) explains the discovery schema correction after candidate 18.3.0.

## Review timing follow-up

After the user's real-upload review, normal browser polling was reduced to **2.5 seconds** and successful workflow observation scheduling to **2 seconds**. Observed dialog stages remain visible for at least **one second**; rapid updates coalesce to the newest snapshot without delaying processing or replaying unobserved stages. Closing, changing scope or losing observation availability cancels pending waits. No migration or paid calls are required for this timing change; running frontend/sync services need the updated code.

Verification: **27 frontend progress/analysis-start tests** and **14 backend sync tests** passed, including fake-clock polling/dwell, newest-update coalescing, reopening, cancellation and scope clearing. Typecheck, production build, lint (existing unrelated warnings), strict OpenSpec validation and diff checks passed. The earlier full-suite and browser evidence above predates this timing-only follow-up.

## Review regression correction

The user's next multi-invoice run exposed a batch-focus bug: a request at outcomes could move the carousel ahead of queued peers, then focus returned to extraction when the next peer started. Focus now selects the earliest unfinished batch cohort, including queued work before later running stages. A regression verifies that outcomes-running + extraction-queued stays at extraction, remains there when the peer starts, then advances to matching only when extraction completes across the cohort.

Default dialog content now follows the mock more closely: carousel, concise stage/completion explanation and actions. Counts, timestamps and the clearance/payment clarification moved under collapsed **Processing details**. Stalled/unavailable alerts remain visible. Presentation allows the 1.4-second animation to finish plus one settled second (2.4 seconds minimum), coalescing to the latest observation.

Verification: **28 frontend progress/analysis-start tests**, **19 backend progress/sync tests**, typecheck/production build, lint (pre-existing warnings), Ruff and strict OpenSpec validation passed. No migration, paid calls or business processing changes were introduced. Production-build desktop/390-pixel browser regression also passed and the simplified dialog captures were refreshed and visually reviewed. Running API/frontend services require updated code.

## Ordered completed-stage presentation

The user clarified that every completed stage must still be shown. This supersedes the earlier latest-snapshot-only presentation choice. The carousel now visits all confirmed stages in order, including readiness completed before analysis and stages completed between polls or before first opening. Each visit allows the 1.4-second transition plus one settled second. Completed steps say **Completed**; a terminal batch explicitly says processing has finished while its stage recap continues. Actual results and View cases stay available immediately. Unavailable stages are not fabricated; closing, scope changes and observation outages cancel/pause presentation.

Verification: **28 progress/analysis-start frontend tests** passed, including all-five completion before opening and extraction-to-completion between polls, ordered pauses, cancellation and unknown stages. Typecheck, lint (pre-existing warnings), production build, strict OpenSpec validation and diff checks passed. The production-build browser check also passed on desktop and 390 pixels with an immediately completed snapshot: readiness → extraction → matching → reconciliation → outcomes, recorded in browser-results.json with measured presentation intervals. This is presentation-only; no worker delay, migration or paid calls were introduced.

## Limits and review handoff

Apply `app_0030` and `wf_0008` explicitly before detailed progress deployment; persistent developer/demo databases were not migrated. Legacy stage detail remains unavailable. No real provider calls, commits, pushes or archive operations were performed.

The 1,000-request fixture verifies **inspection**, not a new processing capacity. Its ordinary publication hit the existing timeout/context-size limits and rolled back; metadata setup used a harness-only 120-second/128-MiB allowance. Production's 10-second publication budget, 16-MiB snapshot bound and existing business-pipeline capacities are unchanged. Screen-reader semantics and announcement stability were tested; no live assistive-technology session was run.

Review completed: the user confirmed the corrected stage transitions work in the live demo, then requested sync and archive.

### Recording regression (2026-11-25)
Inspected user recording at 0/3/9/15 seconds: extraction remains centered before outcomes, with no intermediate cards. The prior confirmation-only recap could skip cards without telemetry, and unavailable observation bypassed the presentation cursor. Presentation now starts at readiness, visits every intervening card for 2.4 seconds while preserving reported states, and freezes during observation outages. Added a fifteen-second extraction-to-outcomes regression and outage regression. Production build and six hook tests passed; progress/analysis-start tests passed (30 tests across three files). Lint retains existing cases warnings. No paid demo started, and live-provider acceptance remains unverified.

### Sync and archive — 2026-11-25
User confirmed “okay now it works” after testing the corrected build and explicitly requested sync/archive. Synced five requirements into [analysis persistence](../openspec/specs/analysis-persistence/spec.md) and seven into [owner intake workspace](../openspec/specs/owner-intake-workspace/spec.md), preserving existing purposes and requirements. All 27 CLI-tracked tasks and all artifacts complete. Archived the change and refreshed links. All 35 maintained specs pass normal validation; strict validation flags only three pre-existing long-description warnings in unchanged analysis-persistence/workspace-navigation requirements. Final UI verification: 30 targeted tests and production build passed; user's live test resolves the prior live-flow acceptance limitation. No commit or push performed.
