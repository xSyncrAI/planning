# xSyncrAI-078 verification

## Scope and reference

Approved change: `expand-visual-processing-pipeline`. Reference HTML SHA-256:
`76b882edc91320da351ff2527165748917191c69b773a6c55483a29f04b904ce`.
The production UI uses real scoped read endpoints; browser captures below substitute
synthetic API observations to exercise every state deterministically. They are not
claims of worker/provider end-to-end execution or increased processing capacity.
No paid calls, persistent demo resets, commit, push or archive were performed.

## Service and functional checks

- Targeted backend suite: **77 passed** across `test_batch_progress`,
  `test_progress_contract`, `test_progress_outcomes`, `test_cases` and
  `test_analysis_requests`. Ruff passes for changed Python files.
- `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_progress`:
  disposable current-baseline migration/API checks passed before adding the
  accepted-witness fixture. This covers real v2/outcome routes, foreign access,
  bounded request pagination, source/request cohorts, old progress compatibility,
  duplicate/expired telemetry fencing and 1,000-request inspection.
- `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_progress --outcomes-only`:
  passed with the existing analysis-request regression suite and new seeded
  acceptance witnesses. Verifies all three recorded categories, unknown acceptance
  coverage, never-accepted historical/invalid results, unchanged categories after
  supersession/current case changes, foreign organization and wrong submission
  denial. Seeded witnesses test reads; they do not establish actual business
  pipeline execution. Every disposable resource is cleaned by its harness.
- Full final frontend suite: `npm run test -- --maxWorkers=1` — **661 tests passed
  across 44 files**. This includes execution-only legacy fallback, terminal stage
  recovery, independent terminal summary recovery, Human-resolved/unknown categories,
  mixed blocked peers and all-failed processing. An initial broad parallel run was
  interrupted after machine-contention timeouts; the complete single-worker rerun
  passed. The final targeted progress suite also passed all 31 tests.
- `npm run build`: passes typecheck and production build; the existing large-chunk
  warning remains. `npm run lint` has only existing cases warnings, none in the new
  processing files.
- `backend/.venv/bin/python scripts/contracts.py check` and frontend
  `npm run contracts:check`: pass, including five frontend manifest/schema checks.

## Contract publication

Local immutable candidate **25.0.0** adds v2 stage blocked counts and the accepted-run
summary. Its migration note explicitly includes pre-existing, previously unexported
optional readiness/capacity properties and AI-usage reads already in the checkout.
The conservative comparator requires a major version for changed existing schemas;
078 did not modify that unrelated runtime behavior. Prior snapshots are untouched,
consumer provenance is synchronized, and no database migration was added.

## Telemetry finding

Running requests without detailed stage payloads deliberately retain recorded
execution totals while their stage observation is unavailable. Offline fixtures and
real route checks reproduce this condition. No worker propagation change was needed;
the exact cause of the supplied recording's intermittent missing observation remains
unproven. The concrete aggregation defect that folded blocked work into queued is
corrected only in additive v2, preserving the released v1 wire behavior.

## Browser and visual comparison

`frontend/acceptance/visual-pipeline.mjs` reads the pinned mock and the production
preview, captures each of the five scenes and all nine scenarios at **1440px** and
**390px**, and checks page/dialog bounds, count-label fit, large-cohort aggregation,
static unavailable/stalled/completed scenes, summary recovery without reopening,
on-demand activity, focus return, reload discovery and reduced motion.

App/mock captures share synthetic counts, viewport, zoom and settled animation.
Matched screenshots are named `app-<state>-<width>.png` and
`mock-<state>-<width>.png`; `app-expanded-<width>.png` shows real request-inspection
composition using synthetic read responses. Browser results pin the final production
index digest independently of the mock digest.

Manual comparison confirmed scene layouts, colors, counters, request strips, badges,
alerts and completion composition. Corrections made during comparison: centered scene
copy, removed browser-default heading margins, matched carousel stride/radius,
prevented the mobile Completed label and short request IDs wrapping, improved
neighbor-label contrast, and added the close control. Production adaptations are
intentional: existing application icons/theme, real-data freshness and acceptance
coverage, Human-resolved support, persistent actions/internal scrolling, pause motion,
and separate real request-activity disclosure replace the mock's designer controls
and sample-only labels. No approved product feature was omitted.

The final-build browser run passed both viewport matrices with zero page errors.
Production index SHA-256: `aafb0baf5d2aea78b084b58584950c05ac2821be9339feb02414b89fee459b76`.
The legacy 074 presentation regression also passes desktop/narrow navigation,
reload, disconnect/reconnect, ordered dwell/recap, keyboard focus and reduced motion.
The owner acceptance progress adapter now runs both harnesses. Live assistive-technology testing and paid-provider execution were not run;
keyboard, accessible labels, stable announcements and reduced motion have automated
coverage. Task readiness is for user review, not a claim of independent user signoff.
