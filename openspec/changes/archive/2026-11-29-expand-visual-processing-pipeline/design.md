# Design

## Context

See [proposal](proposal.md) for motivation and [task 078](../../../tasks/xSyncrAI-078.md) for scope/status. The user approved the mock and explicitly requested apply on November 29, 2026. This design records the approved approach; task 078 and its evidence carry current implementation and review status.

Current production code already has five-stage snapshots, 2.5-second bounded polling, a 15-second timeout and capped reconnect backoff, revision guards, durable submission discovery, and an ordered presentation cursor with a 2.4-second minimum display. `useStageDwell` changes the returned `active_stage` for presentation, so consumers must retain the original snapshot for live state. `ProgressWorkspace` currently places most counts in a disclosure and bases floating motion on overall processing rather than the displayed stage's own running state.

`backend/src/batch_progress.py` aggregates selected-submission request observations, marks stage totals unknown when observations are missing, and can report unavailable observation while recorded execution totals are still queryable. The recording establishes this symptom, not its cause. `/progress/requests` already supplies bounded request observations; `/execution` supplies recorded execution/disposition totals. Neither the progress model nor the generic current batch summary supplies a pinned accepted-run business-outcome breakdown. Exploration located the authoritative source: `app.run_acceptances` (app_0029), immutable per organization/case/request, with recorded `auto_cleared`, `awaiting_review` and `human_resolved` outcomes. Existing case-history reads already use it. The current single frontend `Entry.error` cannot express independent read failures. A direct aggregation reproduction also confirmed that a blocked matching participant is folded into queued stage counts.

### Approved reference

- `mocks/index.html`, SHA-256 `76b882edc91320da351ff2527165748917191c69b773a6c55483a29f04b904ce`, user approved November 29, 2026. Capture the actual content hash again before implementation; explicitly review any subsequent visual drift.
- [Mock walkthrough](../../../mocks/README.md#animated-batch-processing-preview), Batches → Pipeline design preview and New batch → Run sample batch. Relevant functions: `processingBody`, `processingScene`, `processingWorkload`, `processingCarousel`, `processingSnapshot`; CSS includes `.pipeline-live`, `.pipeline-grid`, `.pipeline-scene-panel`, `.pipeline-workload`, `.stage-activity`, `.pipeline-alert`, and the final responsive/reduced-motion overrides.
- The mock's four files, fifteen requests, 6/9 completion split and thousand-request scenario are fixtures, not production constants. Its request activity rows are illustrative, not persisted events. Prior DOM checks passed 155 assertions; rendered geometry was not verified because browser access failed. User acceptance of the mock does not replace app/mock visual QA.

## Goals / Non-Goals

**Goals:** Translate the complete approved composition into React/Material UI using server-owned counts; separate live state, presented stage, and observation quality; reuse existing durable identity and request reads; retain bounded work for large batches.

**Non-Goals:** New analysis capacity, processing rules, provider configuration, payment authority, a new batch-results page, a chronological event store, and production design controls. Do not change existing task completion states, old immutable runs, polling frequency or worker pacing to make animations look better.

## Decisions

### 1. Separate live and presentation models

Keep the validated incoming snapshot immutable as the live model. Give the carousel a distinct presentation-stage value from the dwell hook instead of letting its cursor become the semantic live stage. Header, counters, accepted results and banner use live state; scene and caption use the presentation stage plus that stage's recorded state. Preserve ordered 1.4-second movement and one settled second, outage freezing, cancellation, fast-stage completion and reopening behavior. Label completed recaps immediately and keep results available. Reusing the cursor-adjusted snapshot everywhere would preserve the misleading lag seen in the recording.

### 2. Compose reusable visual components

Extract stage illustration, activity badge, request distribution, outcome summary and freshness components under `frontend/src/progress/`. Reuse the existing theme and icons; implement decorative documents, links, field blocks, comparison panel and tray in CSS/DOM without external assets or new runtime packages. Use the approved two-column scene/workload layout, stacked below 650 pixels, an internally scrollable dialog, and a compact reopenable banner.

Animate only a displayed stage explicitly observed running while overall processing is active and observation available. Never reveal invented field values, matched references or passed checks. Completed readiness is static and says it predates analysis. OS reduced motion takes precedence over a local pause-motion control; pausing motion never pauses processing or polling. Do not ship scenario selectors, feature switches, previous/next, autoplay, replay, sample publication or End preview. Always display all approved product features, with technical detail expandable.

### 3. Keep cohorts and unknowns explicit

Map execution `pending` to the UI's Queued label; retain `running`, `completed`, `failed` as disjoint request states. Render count tiles for known totals through 30 and aggregate segments for larger totals. Tiles are anonymous units, never invented invoice identities. Show textual counts and an accessible distribution label; no percentage or elapsed-time prediction. Do not sum overlapping stage badges. File readiness and repeated `member_work` retain their own units. Unknown denominators do not determine strip fractions. Preserve invalid, historical, superseded and pending-import accounting in details. Superseded is an overlapping current-state attribute, not a disjoint execution or acceptance disposition; an accepted request remains part of its recorded run summary after a later rerun.

### 3a. Preserve blocked participants through an additive progress version

The existing aggregation folds a derived blocked participant into `queued`; setting only a stage-level label cannot represent mixed active/queued/blocked cohorts. Add `/progress/v2` with a closed `batch-progress-v2` response whose stage counts include `blocked` and satisfy completed + running + failed + queued + blocked = total when the denominator is known. Preserve the released `/progress` v1 and existing clients. Do not reinterpret blocked stage work as a fifth execution-request state: the four workload tiles still use execution totals.

Derive blocked membership from recorded failure/prerequisite facts and retain completed earlier stages. A mixed stage exposes blocked counts alongside running or queued peers; an exclusively blocked stage reports blocked. New clients prefer v2 and fall back to v1 on explicit unsupported-version/route responses. Legacy views label missing blocked detail and never invent counts or imply known terminally prevented work will start. Add contract and aggregation tests for all-blocked, mixed, missing-telemetry and earlier-completed-stage cases. This version change is for blocked cohort accounting, not frontend receipt timestamps.

### 4. Distinguish read availability from worker freshness

Track successful application read receipt time separately from server-reported `observed_at` and `last_progress_at`. A successful read can expose current recorded execution state even if worker telemetry is unavailable; describe it as recorded totals, not proof of current worker advancement. On full refresh failure, retain values marked last observed. Stage-detail unavailability and stalls stop stage activity motion and preserve context. Processing failure is a separate, visible state.

Replace the shared error flag with per-read availability, last successful receipt time and safe failure status for execution totals, stage observations, outcome summary and expanded request activity. Each source keeps its last good value and independently scoped stale label; stage availability and worker advancement timestamps remain server-owned. A failed activity/summary read cannot invalidate current execution totals. Retain `/progress` v1 and `/execution` fallback for older deployments and use the additive blocked-aware version when supported. Reproduce running/no-payload, timeout/reconnect, legacy telemetry, and mixed-cohort behavior using sanitized offline fixtures. If a genuine telemetry propagation defect is demonstrated, correct that bounded path with revision/fencing regressions; do not manufacture observations, mute warnings or introduce automatic job retries. Treat the recording as diagnostic evidence, not a proven defect diagnosis.

### 5. Add a bounded accepted-run outcome read

Add a closed, versioned read-only resource at the existing selected-submission base plus `/progress/outcomes`. Include organization/batch/submission identity, observation time, accepted result coverage, auto-cleared/review-required/human-resolved categories and explicit unavailable coverage. Join selected submission membership to persisted result dispositions and `app.run_acceptances` using organization/case/request/result identities, with one bounded database projection; do not fetch all case details or use current organization/batch review totals. Existing `/progress`, `/execution` and request inspection remain compatible.

Categories describe **accepted run outcomes as recorded**, not today's human-review queue or a later rerun. Never-accepted historical or invalid results cannot establish clearance. A later superseding run does not erase an original acceptance record: preserve its category and expose non-active status separately. Map `awaiting_review` to Review required, `auto_cleared` to Auto-cleared and `human_resolved` to Human-resolved; do not fold human resolutions into deterministic auto-clearance. These categories plus explicitly unavailable acceptance coverage account for accepted results. If retained data cannot classify a legacy accepted result, expose unknown coverage rather than infer it. Summary failure does not erase execution totals. Independently read summary/progress snapshots carry their own as-of metadata; if coverage disagrees during import, show updating/unavailable coverage and refresh rather than force counters to agree or fill gaps with zero. Keep View cases linked to the current batch-filtered review queue, clearly separate from the run summary.

### 5a. Recover the summary after execution becomes terminal

Do not make outcome-summary recovery conditional on nonterminal execution. While the page is visible and the selected run's summary has a transient failure or unresolved acceptance-coverage mismatch, retain the terminal header and retry only the needed read through the shared nonoverlapping scheduler. Use the existing 15-second timeout, 2.5-second normal interval and failure backoff capped at 30 seconds; no new job commands or provider calls occur. Hidden pages pause and resume on visibility return. Scope changes, logout, authorization loss and component teardown cancel pending requests and discard late responses.

Stop automatic summary retries once a terminal summary successfully matches the selected run's accepted coverage, or explicit unsupported legacy coverage is returned. Unclassified legacy outcomes remain an honest coverage gap, not an endlessly retried transient fault. An explicit refresh or reopening permits another read. Expanded request activity has its own availability and is fetched only while its disclosure is open; closing that disclosure cancels its requests without suppressing summary recovery. Verify terminal-summary outage/recovery without reopening and continued accessibility of already known results.

### 6. Use request observations for expandable activity

Load `/progress/requests` and, where needed, the existing bounded request execution read only while the activity disclosure is open. Join only within the selected submission by real request ID, preserve cursor bindings, cancel on close/scope changes and discard late responses. Missing payloads remain unknown. Use safe recorded reasons; no raw evidence or provider responses. The compact activity area summarizes counts; it must not imply a chronological event feed without an actual event source.

### 7. Require functional and visual acceptance

Test every mock scenario: live, concurrent, stage-unavailable, full outage, stall, partial failure, completion, recap and thousand-request aggregation. Add zero/unknown totals, all-failed, invalid/historical/superseded dispositions, independent outcome-read outage through terminal recovery, human-resolved acceptance, superseded-but-accepted run stability, blocked/queued mixed cohorts, current case review/rerun after run acceptance, stale responses, legacy data and organization/session changes. A thousand-request display fixture proves bounded inspection, not a new processing limit.

Capture comparable app/mock desktop (1440px) and 390px states with the same synthetic counts, zoom and settled state. Pin build and reference identities. Review every scene, counter, badge, alert, outcome and action, including collapsed/expanded details and reduced motion. Record differences and fix material gaps before completion; automated functional checks alone do not establish visual parity.

## Risks / Trade-offs

- [Intermittent telemetry loss remains unexplained] → deterministic coverage and a specific reproduction audit before any worker change; document the actual cause or the tested missing-observation handling.
- [Outcome categories leak newer review state] → use immutable accepted-run evidence with explicit basis, coverage and independent observation metadata.
- [Animation implies work or hides failures] → gate on the displayed stage's recorded state and retain visible text/error accounting.
- [Dense narrow-screen content] → stacked cards, internal scroll, readable labels and visible keyboard focus; verify actual 390px rendering.
- [Polling or request activity multiplies work] → retain existing nonoverlapping polling and fetch bounded activity only on demand; clear all scope-bound state on identity change.

## Migration Plan

No database migration is assumed: reuse persisted submission membership, job dispositions and immutable `app.run_acceptances` records. Deploy the additive blocked-aware progress v2 and outcome read before the frontend; preserve released v1 consumers and explicit legacy fallbacks. Implement and contract-check the additive outcome read first; ship the UI with explicit fallback for older deployments/unsupported coverage. If inspection demonstrates required recorded data is absent, retain explicit unknown legacy coverage; do not backfill manufactured outcomes. Rollback the UI and additive route independently without altering stored inputs, results or workflow behavior. Run backend contracts, frontend validation and scoped acceptance before retaining a demo build. Sync/archive and commits remain separate user-requested operations.

## Open Questions

Only presentation refinements such as exact scene spacing or copy remain deferrable to matched visual review. There is no unresolved product-scope decision required to review this plan; telemetry reproduction and bounded query/index verification remain implementation checks within the chosen read-only approach; the immutable acceptance source and its three known categories are now resolved.
