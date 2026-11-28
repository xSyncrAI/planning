# xSyncrAI-059 verification — November 28, 2026

The `build-evaluation-workspace` implementation delivers publication/UI capability using invented, explicitly labeled development aggregates. No private held-out inputs, labels or seeds were read; no live provider evaluation was run. Genuine held-out acceptance remains pending 064.

## Service and contract checks

- Backend full regression with loopback permission: `cd backend && .venv/bin/python -m pytest -q` — **795 passed, 10 platform skips**. The initial sandbox run denied five scanner socket binds; rerunning with loopback access passed. A new OpenAPI test was corrected to distinguish path parameters from the existing correlation header, then the complete suite passed.
- `backend/.venv/bin/python -m pytest database/tests -q` — **11 passed**.
- `PYTHONPATH=backend:. backend/.venv/bin/python -m database.verify_evaluation_publication` — passed prior-head upgrade, disposable downgrade/re-upgrade/catalog checks, real evaluator publication, identical/conflicting retry behavior, foreign-batch rejection, injected interruption rollback, publisher label/evidence/mutation denial, real runtime privilege denials, all three reader roles, pagination, revocation and explicit batch-slice reads. The independent-shaped test report uses invented values and is not held-out evidence.
- `backend/.venv/bin/python scripts/contracts.py check` — passed independent exporters, immutable candidate snapshots and consumer provenance. Current consumers use **24.0.0**, including measured/unavailable/discovery examples. Candidate 23.0.0 is retained as the superseded intermediate publication; 24 adds complete path/query/security declarations and executable evaluation examples.
- Changed Python files pass Ruff lint and format checks. Repository-wide lint reports 50 existing line-length findings solely in unchanged `database/verify_cases.py`; these were not widened into this change.
- Frontend complete tests with bounded worker concurrency: **630 passed**. The initial full run exposed the obsolete Evaluation-placeholder assertion (updated for the delivered route) and unrelated timing failures under 42 workers; the complete suite passed with two workers. Production build passed with the existing large-chunk warning. `PATH=/opt/homebrew/opt/node@24/bin:$PATH VITEST_MAX_WORKERS=2 npm --prefix frontend run check` passed typecheck, lint (existing warnings), all 630 tests and five contract regression checks. Frontend examples come from its own frozen consumer snapshot so container builds do not depend on backend checkout paths.

## Browser and persistence evidence

`PYTHONPATH=backend:. backend/.venv/bin/python -m scripts.verify_evaluation_workspace` starts harness-owned PostgreSQL, publishes through the real evaluator credential, starts the actual backend and serves the production frontend. A synthetic real session cookie is issued in harness-owned storage; no application authentication bypass is added. It checks the same report before and after a real API process restart, then runs Chromium acceptance. Services and PostgreSQL are removed by harness identity on exit.

Passed real API reads, the explicit development warning, keyboard run/path selection, URL persistence/reload/back navigation, 1440px desktop and 390px mobile layouts, no horizontal page overflow, no independent publication, and injected 503/403 clearing/retry behavior. Browser page errors were empty. Component tests additionally fence late old-organization responses. The initial mobile check detected an overflowing run selector; the corrected selector remains within 390px. Metric cards retain the mock's six-card hierarchy with expandable detailed measures, current application theme and separate operational review activity.

Screenshots reviewed:

- [Desktop publication](evaluation-desktop.png)
- [390px publication](evaluation-mobile.png)
- [No independent publication](evaluation-unavailable-mobile.png)
- [Dependency error](evaluation-error-mobile.png)

## Deployment and remaining acceptance

Deploy explicit publisher bootstrap and app_0031, then backend and updated consumers, before publishing measurements. See the [producer/deployment contract](../../../backend/examples/evaluation/README.md), [schema](../../../backend/examples/evaluation/report.schema.json) and [development report](../../../backend/examples/evaluation/development-report.json). Existing private profiles remain valid; runtime roles cannot reach publisher authority or labels.

Review this delivered capability, then use the separate 064 workflow to execute and score a genuine independent cohort. Verify that real report in the Evaluation page before marking the full 059 story Done. No archive, commit, push or retained-environment migration was performed.
