# xSyncrAI-078 — Expand the animated processing pipeline with visual workload and outcomes

| Field | Value |
| --- | --- |
| Status | Done — implementation and follow-ups reviewed; specs synced and change archived |
| Owner | Unassigned |
| Priority / scope | P1 / Core; estimate Unestimated |
| Dependencies | [042](xSyncrAI-042.md), [073](xSyncrAI-073.md), [074](xSyncrAI-074.md) — Done |
| OpenSpec change | [expand-visual-processing-pipeline](../openspec/changes/archive/2026-11-29-expand-visual-processing-pipeline/proposal.md) |
| Requested | November 29, 2026 — user approved the expanded mock, reviewed through explore/update/propose, then explicitly requested apply |
| Backlog acceptance | [078 acceptance and dependencies](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-078--expand-the-animated-processing-pipeline-with-visual-workload-and-outcomes) |

## Delivered behavior

The real processing workspace now follows the approved [expanded mock](../mocks/index.html): five stage illustrations, four request counters/distribution, concurrent stage badges, independent live status and ordered recap, separate accepted/awaiting-outcome counts, compact batch activity, expandable real request inspection and a recorded-run completion summary. Background browsing, reload discovery, multi-submission identity and early/final View cases navigation are retained. Closing the dialog or pausing motion never pauses jobs.

Additive progress v2 preserves blocked participants separately from queued work while keeping v1 compatible. The accepted-run summary uses immutable `app.run_acceptances`, distinguishes Auto-cleared/Review required/Human-resolved and unknown coverage, and retains original accepted categories after supersession. Execution, stage, summary and request-activity reads have independent freshness. Execution-only legacy fallback and transient stage/summary recovery continue after terminal processing without requiring reopening.

The [design](../openspec/changes/archive/2026-11-29-expand-visual-processing-pipeline/design.md), [delta requirements](../openspec/changes/archive/2026-11-29-expand-visual-processing-pipeline/specs/owner-intake-workspace/spec.md) and [implementation checklist](../openspec/changes/archive/2026-11-29-expand-visual-processing-pipeline/tasks.md) own the detailed contract and implementation progress. This follows completed 074 without reopening its original delivery.

## Verification and review evidence

- [Verification record](evidence/xSyncrAI-078/verification.md) and [acceptance matrix](evidence/xSyncrAI-078/acceptance-matrix.md) retain commands, source/build identity, limitations and product/mock adaptations.
- **661 frontend tests passed** across 44 files with one worker; **77 targeted backend tests passed**. Typecheck/production build, scoped Ruff and frontend lint checks pass. Existing unrelated cases lint warnings and the existing large-chunk build warning remain.
- Disposable PostgreSQL tests verify real new read routes, authorization, telemetry fencing, bounded thousand-request inspection and seeded immutable acceptance/category/supersession reads. These are not paid-provider or full workflow execution evidence.
- [Final-build browser results](evidence/xSyncrAI-078/browser-results.json): all five scenes and nine scenarios at 1440px/390px, zero page errors, bounded large-cohort rendering, in-place terminal summary recovery, on-demand activity, reduced motion, focus restoration and reload discovery. The final build digest matches the retained captures.
- [Legacy 074 browser regression](evidence/xSyncrAI-078/legacy-074/browser-results.json) covers five-stage transitions/recap, legacy endpoint fallback, navigation/reload/reconnect, keyboard and reduced motion. The owner-application progress acceptance adapter now runs both harnesses.
- Manual app/mock comparison corrected scene alignment, heading margins, carousel spacing/radius, mobile count-label wrapping, short request-ID wrapping, neighbor contrast and the close control. [Desktop example](evidence/xSyncrAI-078/app-extraction-1440.png), [390px example](evidence/xSyncrAI-078/app-extraction-390.png), [completion](evidence/xSyncrAI-078/app-completed-1440.png), and [expanded inspection](evidence/xSyncrAI-078/app-expanded-390.png).

## Verification boundaries

The approved mock HTML hash remains `76b882edc91320da351ff2527165748917191c69b773a6c55483a29f04b904ce`. Scenario/design controls, sample identities and fixed counts remain mock-only. Production scenes are illustrative; they never claim observed field values, matched references, check passes or payment authority. Known/unknown files, requests, repeated member work and import dispositions remain separate.

Local contract candidate **25.0.0** is validated and synchronized. Its [migration note](../backend/contracts/releases/25.0.0/migration-plan.md) explicitly records the already-existing readiness/capacity schema drift included alongside 078's additive routes; prior releases and unrelated runtime behavior are unchanged. No new database migration is required on the current baseline. The updated API/pipeline was confirmed in the local demo; subsequent frontend rebuilds deployed the reviewed scroll fix and card styling.

The recording's exact telemetry-loss cause remains unproven: missing worker payloads with readable execution totals are reproduced and handled honestly; no worker propagation change was needed. Live assistive-technology testing and paid-provider execution were not run. Browser evidence uses explicitly synthetic API observations; a thousand-request display does not establish new processing capacity. The user accepted the delivered pipeline and both visual follow-ups, then explicitly requested sync and archive. No commit or push was performed.

Planning validation, backlog consistency, artifact links, whitespace checks and the final build/evidence digest reconciliation passed. All 24 OpenSpec implementation items are complete.

## Next handoff

Review and archival are complete. No additional workflow is started; repository commit/push remains a separate action.

### Review follow-up — modal scrolling (2026-11-29)

User recording reproduced a second scroll area: the modal paper was 938px tall with 1847px desktop / 2194px mobile scroll height. The hidden live announcement used MUI numeric width/height `1`, meaning 100%, instead of one pixel. Changed these to explicit pixel values, anchored the announcement within the content, contained overscroll, and prevented the paper from scrolling. Desktop and 390px browser measurements now show paper clientHeight = scrollHeight = 938px and scrollTop = 0 after scrolling to the end; normal content scrolling remains available. Added browser regression assertions for paper bounds and visible header/footer at maximum scroll.

Follow-up validation: 25 affected frontend tests passed; production build passed; full visual browser matrix passed at 1440px and 390px with the new scroll-boundary assertions, including expanded details. Captures/results: `/private/tmp/xsyncrai-078-scroll-check`. Local demo frontend image rebuilt for review.

### Review follow-up — batch card styling (2026-11-29)

Added tinted AI call/input/output/total metric tiles, stage icons, refresh icon, and purple header accent. Batch files now use a blue header accent, file count, CSV/document icon tiles, security/normalization icons and download icons. Preserved existing counts, status text, actions and usage coverage warnings. Production build and 17 affected intake tests pass; inspected synthetic desktop (1440px) and mobile (390px) screenshots with no horizontal overflow.

## Review, specification sync and archive — November 29, 2026

User approved the working pipeline, scrolling correction and batch-card styling, and explicitly requested sync/archive. Synced four added analysis-persistence requirements and eight added plus one modified owner-intake-workspace requirement, preserving Purpose sections and unrelated scenarios. All 24 CLI-tracked tasks and all four planning artifacts were complete. Both deltas were compared against maintained specs before collision-safe archival.

Maintained specifications: [analysis persistence](../openspec/specs/analysis-persistence/spec.md) and [owner intake workspace](../openspec/specs/owner-intake-workspace/spec.md). Validation: change strict check passed; all 37 main specs passed with existing long-description warnings. Backlog/index/task status is Done. Existing verification limits remain documented above.
