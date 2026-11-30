# Processing pipeline acceptance matrix

Reference: mocks/index.html SHA-256 76b882edc91320da351ff2527165748917191c69b773a6c55483a29f04b904ce.

Matched synthetic API app/mock comparisons captured at 1440px and 390px with settled animation states. Final-build identity and browser assertions are recorded in browser-results.json; screenshots do not claim provider/worker E2E.

| Scenario | Required elements | Functional / visual evidence |
| --- | --- | --- |
| Live processing | Five scenes, request counters/tiles/strip, observed-running motion only | app-extraction-1440.png / app-extraction-390.png; five scene pairs; observed-running gating |
| Concurrent | Separate stage badges; no summed unique cohort claim | app-concurrent-1440.png / app-concurrent-390.png; request counts remain separate |
| Stage unavailable | Fresh recorded execution retained, scene static, unknown stage detail | app-stage-unavailable-1440.png / app-stage-unavailable-390.png; execution fallback regressions |
| Full outage | Retained counts marked last observed; no fabricated terminal state | app-disconnected-1440.png / app-disconnected-390.png; retained execution/activity labels |
| Stalled | Last actual advancement distinct from successful read; scene static | app-stalled-1440.png / app-stalled-390.png; static scene and advancement warning |
| Partial failure | Visible failure count; blocked peers distinct from queued | app-failure-1440.png / app-failure-390.png; backend mixed blocked cohort tests |
| Completion | Recorded auto-clear/review/human-resolved categories; View cases | app-completed-1440.png / app-completed-390.png; immutable category SQL witnesses and Human-resolved/unknown UI tests |
| Recap | Immediate terminal header, completed stage labels, ordered dwell | app-recap-1440.png / app-recap-390.png; existing hook dwell tests and legacy browser regression |
| 1,000 requests | Aggregate strip, bounded optional activity | app-large-1440.png / app-large-390.png; bounded 25-request activity and no tile explosion |
| Cross-cutting | Legacy/zero/unknown/all-failed; scope isolation; summary recovery; focus/reduced motion | app-expanded-1440.png / app-expanded-390.png; scope/focus/reduced-motion and terminal stage/summary recovery regressions |

## Initial verification

- Backend 14 targeted tests passed: v1 compatibility, v2 blocked/mixed cohorts, unknown stage detail with retained execution, summary coverage/identity and deny-before-query behavior.
- Disposable PostgreSQL progress harness passed: real v2/outcome routes, authorization, bounded pages, worker/sync fencing and thousand-request inspection. No worker propagation change was required: running requests without observed payloads deliberately yield unavailable stage detail while execution remains recorded. This reproduces the symptom, not a definitive diagnosis of the user's recording.
- Frontend 44 targeted tests passed with one worker: existing progress/dwell/start-analysis regressions plus outcome recovery after terminal execution, unsupported-summary handling, independent activity failures, unknown/zero/large cohorts, static completed/stalled scenes, pause motion, request-page joins and scope validation.
- Production build passed. Existing large-chunk warning remains. Accepted-run seeded-witness integration and matched browser checks passed; final-build digest reconciliation is recorded in verification.md.
