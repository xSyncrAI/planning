# Tasks

## 1. Case client and grid dependency

- [x] 1.1 Add and lock a compatible free `@mui/x-data-grid` release without unrelated stack upgrades; verify declared peer compatibility, clean installation and frontend typecheck under the documented Node 24.
- [x] 1.2 Implement scoped list/detail reads, bounded field validation, safe continuation validation, correlation/timeout and session-aware cancellation; verify client tests cover composed queries, malformed/foreign responses, hostile continuations, 401/403/404/409/422/503 and late responses, then run consumer contract checks.

## 2. Server-backed review queue

- [x] 2.1 Replace the `/review` placeholder with the mock-aligned Community grid, literal debounced search, all supported status/type filters and supplier/batch inputs; verify component tests assert combined server requests, Unicode bounds, supersession and absence of local-only sorting/filtering.
- [x] 2.2 Add cursor-backed Next/Previous, 25/50/100 page sizes and Refresh with unknown totals; verify tests cover continuation availability, visited cursors, page-size/filter resets, failed cursor recovery, genuine empty results and no fetch-all or invented counts. Document filter and live-pagination behavior in the frontend README.
- [x] 2.3 Render exact amounts/currencies and independent status/processing/freshness with explicit unknowns; verify tests cover stale prior clearance, pending, awaiting information, failed unchanged reruns, missing supplier/currency, high-precision decimals and unavailable discrepancy/aggregates without invented issue summaries. Document the accepted mock adaptations and the pre-038 empty-queue boundary.

## 3. Read-only case opening and navigation

- [x] 3.1 Add guarded `/review/:caseId` header/state inspection, nested navigation indication and narrowly validated account return targets; verify route tests cover direct links, refresh, missing/foreign cases, pending analysis, safe account handoff and absence of mutations or full-review controls. Document the 057/058 boundary.
- [x] 3.2 Preserve canonical queue URL parameters plus transient visited-page, initiating-row and scroll context; verify tests cover Back to queue, browser Back/Forward, queue reload, missing history fallback, invalid URL recovery, disappeared rows and rejection of external return paths.
- [x] 3.3 Fence requests and clear private queue/header/navigation state on organization, identity, access or session changes; verify delayed-response and session tests show no prior data restoration, correct 401 handoff and distinct 403 denial without automatic business actions.

## 4. Disposable browser acceptance and integrated review

- [x] 4.1 Add a separately owned disposable synthetic-case browser fixture using existing project/database verification patterns, without runtime seed endpoints or changes to normal demo setup; verify cleanup on success/failure, empty queue before seeding, two-tenant isolation and more than one page of persisted cases. Document the exact harness command and prerequisites beside frontend verification instructions.
- [x] 4.2 Run real-session browser acceptance for combined filters, next/previous, case open/return focus/scroll, reload/history, viewer reads, foreign denial and session/organization fencing; verify browsing causes no business mutations and record labeled fault-injection checks for outages/late responses, with desktop and 390-pixel keyboard/screenshot evidence under `tasks/evidence/xSyncrAI-057/`.
- [x] 4.3 Run frontend `npm run check` and `npm run build` on Node 24, aggregate `backend/.venv/bin/python scripts/contracts.py check`, strict scoped OpenSpec validation, backlog consistency and link/whitespace checks; record results/limitations in the task file and align only 057 tracking with actual delivery and review evidence.

## Workflow follow-up

- Review 057 acceptance and retain 036's separate contract-candidate review obligation. Proposal completeness is not implementation or contract approval.
- Sync/archive only when explicitly requested after the appropriate review; case production (038) and full review actions (058) remain separate stories.
