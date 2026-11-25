# Design

## Context

See [proposal](proposal.md) for motivation and story references. The user accepted the exploration recommendations, including earliest unfinished batch stage, including queued peers selection and event-driven transitions across all five stages.

`frontend/src/intake/AnalysisStart.tsx` recovers the initial submission through readiness and polls execution totals every five seconds while batch details are mounted. `backend/src/analysis_requests.py` aggregates application sync state and exposes per-request observation time, but no stage contract. `agentic-workflow/src/contracts/durable.py` permits only executing/validating progress. `durable_worker.py` renews a fenced job while isolated child execution runs. BusinessPipeline loops through the complete frozen registry for each target request, combining extraction and matching in execute_entries and reconciliation/explanation in reconcile_explain. PdfPipeline first resolves the shared extraction set; the credential-owning extraction broker and offline replay must remain separate from presentation telemetry.

Existing analysis-persistence and owner-intake-workspace requirements continue to apply. This additive design does not replace submission or rerun recovery. All six 074 dependencies are recorded Done; related active case-workspace changes remain outside this story.

## Goals / Non-Goals

**Goals:** supply observable stage activity across worker, sync and browser boundaries; preserve exact cohort meanings and recover a workspace banner independently of a batch page; reuse the mock's five-card visual language with real lifecycle timing.

**Non-Goals:** redesign orchestration, allocate shared receipts, change extraction budgets, expose provider content, add cancel/retry mutations, implement the full review workspace, manufacture per-file business stages, or authorize paid acceptance calls.

## Decisions

### 1. Add progress separately from immutable business transport

Introduce a closed `batch-progress-v1` application read model and an explicitly versioned internal observation extension. Do not rewrite frozen v2/v3/v4 inputs/results or expand the released skeleton Progress enum silently. Capability negotiation identifies stage support; older workers remain usable with stage detail unavailable. Update both service contract copies, documented HTTP snapshots and compatibility tests together.

The public model includes organization_id, batch_id, submission_id, progress_version, monotonic projection revision, observed_at, last_progress_at, observation availability, processing summary, existing execution/disposition totals, stage summaries and bounded safe reason codes. Request detail also identifies request_id, job_id, attempt_generation and sequence. Five stage identifiers are readiness, extraction, matching, reconciliation and outcomes. Each stage carries status, count unit, cohort identity, known total or null, queued/running/completed/failed counts and timestamp where supported. Timestamps are server UTC; client fetch time is not last progress.

Choose additive progress endpoints under the existing authorized organization API: `GET /batches/{batch_id}/analysis-submissions/{submission_id}/progress`, paginated request progress under that resource, and paginated `GET /analysis-progress` discovery for unfinished initial submissions. Reuse current read authority, missing/foreign-resource behavior and bounded cursor patterns. Discovery returns up to 20 summaries per page; details cap request pages at 100. Returning from another route needs server discovery, so browser storage alone is insufficient. A separate endpoint avoids changing existing execution clients' closed validation.

### 2. Persist bounded observations through the supervisor

Add explicit database migration/role tooling for workflow per-request/per-attempt stage snapshots and application progress projections. Maintain a bounded snapshot per stage and current member cursor, rather than an unbounded event transcript. Persist generation, sequence, stage status, unit/cohort, bounded counters and last advancement time. Preserve terminal attempt summaries within the existing bounded retry history. Sequence advances on actual transitions/counter changes, not heartbeat renewal. Repeated events are idempotent; late generations and expired leases cannot write, including lock-wait expiry.

Instrument actual business/PDF operations before/after extraction, matching, reconciliation, explanation and final validation. Since extraction and matching interleave per registry member, stage counters can show both unfinished concurrently; no global linear barrier is introduced. Supervisor-owned PDF extraction observations come from broker reservations/replay/validated completion, not a child assertion that a paid call succeeded. Replay verification must not masquerade as a new provider extraction.

Use bounded, allowlisted child progress frames multiplexed with the existing broker protocol for assisted/PDF execution and an equivalent framed streaming path for deterministic business execution. Validate membership/cohort, counters, frame size, sequence and allowed lifecycle; sanitize before fenced persistence. Keep independent renewal, deadline, resource limits and child cleanup intact. Progress never becomes evidence for business result validity. Legacy one-shot skeleton output remains unchanged. Rate-limit counter flushes to at most one per second per job, while flushing stage transitions and terminal state; heartbeats preserve the latest snapshot rather than resetting it to executing.

Alternative: infer stages from elapsed time or durable broad status. Rejected because it cannot distinguish real concurrent work or outages. Graph-node-only instrumentation is also insufficient: the current coarse nodes contain several visible stages.

### 3. Project via sync; keep application authority

Sync validates version and all request/job/context identities before storing a newer stage snapshot under its existing ownership fence. Progress and execution metadata are recovered through normal bounded status polling; duplicate, superseded and out-of-order responses do not overwrite current projections. Application API reads its own projections, never workflow credentials or private tables directly. A monotonically increasing public revision covers the combined application projection so browser response ordering is unambiguous.

Readiness derives from actual included/excluded intake membership, validation/preparation and committed finalization. For accepted submissions, show the frozen included cohort's prior readiness, while preserving excluded/failed history as a separately labeled cohort. Extraction uses actual normalization, recorded PDF extraction/replay and current worker activity; completed pre-analysis interpretation is labeled as prior work. No synthetic extraction run is emitted for CSV values already normalized.

Outcomes starts with grounded explanation/final output validation and remains pending through application import/promotion. Existing accepted/historical/invalid dispositions and superseded counts determine the final summary. Historical/superseded completion is not an accepted current outcome; an invalid result is visible as a processing/import failure. Review-needed outcomes are successful processing, not failed jobs. Shared checks and payment authority are unchanged.

### 4. Count request work separately from distinct documents

The primary business-stage cohort is target requests in this immutable submission. A request's stage becomes completed only when all required registry-member work for that stage finishes successfully; active/interleaved work retains running counters and bounded member-work detail. Retries replace the current attempt projection and do not add to logical request totals. Preserve prior attempt failure separately. Terminal failures leave downstream stages uncompleted with a blocked reason.

File counts use distinct scoped document occurrence identities only where authoritative file-level readiness/extraction records exist. Report included, excluded, ready, pending and failed file totals separately; unavailable matching/reconciliation per-file denominators remain null. Per-request repeated registry-member work is explicitly labeled work units and never summed into unique-file completion. A CSV file can contain many invoices; reference files are not invented invoice cases. Stage counts need not add to a single file total because cohorts differ. This avoids changing the complete-context pipeline merely for a visual progression.

### 5. Use deterministic focus and independent freshness

The backend selects the earliest unfinished stage across the entire submission, including queued requests before later running work. A request reaching outcomes cannot move the batch carousel ahead of queued peers; if blocked or unavailable, retain the last observed stage with that explicit label. At terminal completion retain actual completion/result access immediately, finish the confirmed stage recap, then center outcomes with the final summary. Concurrent counts appear in concise explanatory text. Keep all five cards in the carousel track, with neighbors subdued and edge overflow clipped; completed stages can be inspected visually without production Previous/Next controls. Visit confirmed completed intermediate stages in order, including readiness completed before analysis, and label them completed. This presentation recap does not delay execution or result access.

Separate processing state from observation availability and progress freshness. Initial defaults: poll every 2.5 seconds with one in-flight request and a 15-second timeout; unavailable observation becomes visible on failure, with reconnect backoff capped at 30 seconds. Sixty seconds without actual stage/counter advancement while running marks stalled progress with text that work may still be running; a heartbeat alone does not reset it. This is an observation warning, not a new job failure or retry trigger. Queued work shows waiting rather than a false running stall. Stop individual terminal-run polling after final disposition; active discovery can still find other submissions. Pause polling in hidden tabs and refresh on visibility return. These thresholds must be documented and tested with fake clocks.

Alternative: SSE adds connection lifecycle complexity without removing the existing durable sync observation delay. Bounded polling fits the delivered architecture; brief stages can be presented from their confirmed completed states without changing execution.

### 6. Mount one controller in the authorized workspace

Place a progress provider/controller within the session/organization-gated WorkspaceLayout, above Outlet. AnalysisStart registers the committed receipt and opens the dialog; server discovery restores active banners after reload on any route. Each initial submission is separately identified. Show the selected submission banner with a bounded selector/count for other active submissions and paginated discovery, rather than silently dropping concurrent batches. Preserve a just-observed terminal summary until dismissed or scope exit; server discovery need only return unfinished work. Batch detail can always reopen its persisted terminal submission. Reload recovery of unfinished work is guaranteed; terminal notification dismissal is presentation state only.

Replace the batch component's duplicate execution poll with the shared controller's data. Fetch progress only for selected/visible submissions and bounded discovery summaries, not N independent loops. Scope every cache key and request to session, organization and submission. Abort on scope changes; compare response revision and identities before rendering. Preserve existing uncertain-command storage and exact retry behavior. No mutation is triggered by restoring progress.

The public active_stage remains the authoritative batch focus. The browser keeps a separate presentation cursor that visits confirmed completed stages before reaching that focus, including when all work completes before first opening. Processing state, recorded values and result access remain current; presentation never changes a job state or delays import.

### 7. Match the mock with accessible lifecycle timing

Use five distinct tinted icon cards (shield, scan, links, scales, report), floating shadows, centered batch-stage card and 1.4-second slide/scale/fade, following mocks/index.html and mocks/README.md. Keep one centered explanation rather than a duplicate checklist. Keep each observed stage visible through the 1.4-second transition and a further one-second settled pause while the dialog is open, coalescing newer observations into the latest pending snapshot; advance one confirmed stage at a time, including stages already completed before opening. Closing the dialog, changing scope or losing observation availability cancels the wait. The application sync worker schedules successful workflow observations two seconds apart, with its bounded consumer cycle adding at most about one second when idle; error backoff remains unchanged. Terminal, stalled and unavailable states stop decorative floating. Reduced-motion removes floating and animated transforms/fades entirely.

The default dialog contains the carousel, concise explanation and actions. Telemetry counts, timestamps and the clearance/payment clarification live under collapsed Processing details; stalled/unavailable feedback stays prominent. The dialog is modal only while open and offers Continue browsing/close; the surrounding job is nonblocking. Restore focus to the trigger when available, otherwise to the workspace banner. Use text badges as well as colors, decorative icons hidden from assistive technology, and a single polite announcement keyed to meaningful stage/state change, not counter-only polls. Verify keyboard trapping/dismissal, contrast, long names and 390-pixel layout. No mock autoplay, stage navigation or simulation banner appears in production.

## Risks / Trade-offs

- More telemetry crosses an isolation boundary -> closed bounded frames, supervisor validation, rate limiting, fenced writes and malformed-frame tests; no credentials or evidence text in progress.
- Per-request full-registry work is expensive and overlapping -> explicit request/work-unit cohorts; do not redesign reconciliation or overcount files.
- Polling can miss short active intervals -> an ordered recap visits confirmed completed stages, explicitly labeled complete; results and execution never wait for presentation.
- Alive workers can spend over 60 seconds in one operation -> label no recent progress separately from worker failure; never retry based on the UI warning.
- Discovery can expose other users' organization batches -> apply existing organization read authority on every list/detail read and revalidate after revocation.
- Concurrent workspace work can conflict -> keep 074 changes focused on shared progress integration and preserve existing case rerun/decision contracts.

## Migration Plan

1. Add explicit migrations, indexes and narrow service grants for bounded stage snapshots/projections; verify in disposable PostgreSQL. No startup migration.
2. Deploy compatible contract readers, workflow progress capability and supervisor writers, followed by sync projection and application endpoints. Old jobs expose unavailable stage detail; no backfill fabricates events.
3. Enable frontend controller and carousel after endpoint support, retaining existing execution summary fallback on unsupported capability.
4. Roll back frontend and observation writers/readers independently; retain additive tables and historical data until an explicit later cleanup. Existing frozen envelopes, job/result identities and outcome state require no rewrite.

## Verification Strategy

Use zero paid calls: controlled provider responses and deterministic synthetic CSV/EML/PDF evidence. Exercise real worker-to-sync-to-application persistence, lease replacement/restart, broker replay and idempotent result acceptance. Test repeated registry evaluation, mixed failures, 1,000-request inspection capacity where supported, file-versus-invoice counts, stale/out-of-order observations, disconnect/reconnect and terminal dispositions. Verify no payload truncation or unsupported capacity claims. Browser/component tests cover background navigation, reload on another route, multiple batches, authorization scope changes, reduced motion and announcements. Capture desktop and 390-pixel visual evidence against the mock. Refresh owning API/worker docs and contract snapshots only as implementation establishes behavior.

### Recording regression follow-up
The 2026-11-25 recording demonstrates extraction followed by outcomes with intermediate observations absent. The presentation starts at readiness and visits every card up to the authoritative target, holding each for 2.4 seconds. Missing telemetry does not remove a card or fabricate completed state: unavailable stages retain their recorded state and explain that details were not observed. Observation outages freeze the presentation cursor; they never bypass the dwell hook to render the raw backend target. This is ordered presentation, not synthetic execution or inferred completion.
