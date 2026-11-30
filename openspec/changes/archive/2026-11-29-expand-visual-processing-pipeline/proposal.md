# Proposal

## Why

The existing carousel names a stage while changing workload and outcome counts remain in dense text; the user's November 29 recording also shows unavailable stage detail despite advancing execution totals. The user approved the expanded mock and requested a new reviewable task before implementation: [xSyncrAI-078](../../../tasks/xSyncrAI-078.md), following completed 074.

## What Changes

- Carry the approved mock's five stage illustrations, concurrent activity badges, visual request distribution, separate execution/outcome counts, batch activity and expanded request inspection into the real processing dialog and workspace banner.
- Separate immediate live status from the ordered 1.4-second-transition / 2.4-second-dwell carousel recap. Available results remain accessible throughout.
- Treat stage-detail loss, full refresh failure, stalled work and processing failure distinctly. Investigate intermittent missing telemetry with deterministic fixtures; never cover it with simulated animation.
- Add a bounded, authorized submission-scoped read projection for accepted-run outcome categories so completion can show actual auto-cleared/review-required/human-resolved counts from immutable acceptance records, without using current batch review totals as run results.
- Distinguish blocked stage participants from queued work, track execution/stage/outcome/activity freshness independently, and recover unavailable outcome summaries after processing becomes terminal without reopening the dialog.
- Preserve background work, reload recovery, identity isolation and accessibility. Provide static reduced-motion and pause-motion behavior and responsive desktop/390px layouts.
- Keep mock scenario controls, autoplay/replay, feature-comparison switches, illustrative request identities and sample-case publication out of production. No new processing capacities, paid provider calls, business rules or payment authority.

## Capabilities

### New Capabilities

None; extend the existing intake and persisted progress capabilities.

### Modified Capabilities

- `owner-intake-workspace`: expanded visual processing, independent live/recap status, inspectable workload/activity, truthful completion, freshness and accessible motion.
- `analysis-persistence`: independently attributable execution/stage freshness and bounded submission-scoped accepted-run outcome inspection.

## Impact

Primary frontend surfaces are `frontend/src/progress/ProgressWorkspace.tsx`, `ProgressContext.tsx`, `api.ts` and `useStageDwell.ts`, with existing batch-to-case navigation and summary integration. Backend integration points are `backend/src/batch_progress.py`, `backend/src/apis/analysis.py`, closed progress contracts, an additive blocked-aware progress version, and immutable run acceptance inspection. Worker changes are limited to reproducible telemetry defects; workflow execution and outcome authority remain unchanged.

The visual reference is `mocks/index.html` / `mocks/README.md`, approved November 29, 2026; exact hashes and comparison requirements are recorded in the design. This proposal explicitly revises the old default of hiding all workload counts under Processing details. Existing story statuses and maintained specs are unchanged during planning. All production implementation and rendered acceptance checks remain pending user review.
