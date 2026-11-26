# Tasks

## 1. Server cohort and exact counts

- [x] 1.1 Add mutually exclusive cohort/status validation and effective-state review cohort predicates to case collection reads; verify combined statuses, rejected/stale precedence, composed search/type/supplier/batch filters, invalid selectors and legacy status queries in API tests.
- [x] 1.2 Add exact pre-cursor total_count using the same authorized snapshot/predicates as page reads; verify empty and later pages, equal-time ordering, concurrent updates, large exact counts, tenant isolation and safe count failure in database-backed collection verification. Inspect representative query plans within existing timeout budgets.
- [x] 1.3 Bind cohort to continuation validation and publish additive models/OpenAPI examples and HTTP contract documentation; verify mismatched cursor rejection and run `backend/.venv/bin/python scripts/contracts.py check` with regenerated owning snapshots as required.

## 2. Cards and query state

- [x] 2.1 Extend case client/query/context parsing for cohort and exact total_count and change default entry to all; verify invalid URLs, legacy status links, strict continuation checks, exact count parsing and safe malformed-response handling in frontend tests.
- [x] 2.2 Extend reusable summary client scope validation for optional batch without changing Overview behavior; verify organization/batch scope mismatches, exact currencies/coverage, unavailable values and existing Overview regressions.
- [x] 2.3 Implement native pressed-state summary cards and effective cohort/filter headings; remove repeated status controls, show exact matching totals and explain all-created versus completed processing. Verify paired review selection, all/cleared cohorts and single-status deep links with component tests.
- [x] 2.4 Implement atomic card resets retaining batch/page size while clearing supplier/search/type/cursor history, including local inputs and pending search debounce; verify later-page resets, query reload and browser history in component tests.
- [x] 2.5 Implement independently retryable summary/page reads and coordinated Refresh/security clearing; verify loading, empty, 401/403, outages, late responses after identity/batch changes and independently successful sections. Update frontend queue usage/limit documentation alongside these changes.

## 3. Row opening and visual states

- [x] 3.1 Replace the Open column with native supplier opening and guarded whole-row click; match the mock's five-column hierarchy while retaining PO/state/exposure information. Verify keyboard and mouse opening occur once and text selection, modifiers and embedded controls do not navigate unexpectedly.
- [x] 3.2 Update virtualized focus restoration to the supplier action without hardcoded Open-column assumptions; verify filtered later-page round trips, browser Back, scroll restoration, missing-row announcement and direct-link fallback.
- [x] 3.3 Add alternating row surfaces, mint hover/focus and teal leading accents plus scoped amber 2.4-second halo/dot badges; verify static waiting/completed/stale/pending badges and reduced-motion rules, and document changed queue presentation in the frontend guide.

## 4. Integrated acceptance

- [x] 4.1 Use synthetic persistent cases across multiple pages and both review statuses to compare same-scope card/Overview aggregates with unrefined table totals; verify refined counts, batch scope, mixed currencies, incomplete coverage, stale outcomes and live-observation differences. Record reproducible commands and results in the story record.
- [x] 4.2 Perform real-browser desktop and 390-pixel review against the latest mock: keyboard-only cards/row action/return, text selection, focus visibility, contrast, exact long amounts, contained overflow and normal/reduced-motion badge behavior. Save visual evidence and limitations.
- [x] 4.3 Run affected backend/frontend tests, contract checks, frontend lint/type/build checks and existing case detail/correction/history/rerun/Overview regression suites; record actual commands/results, then run OpenSpec validation, backlog consistency and diff/link checks. Keep story status aligned with demonstrated acceptance and required review.

## Workflow follow-up

- Request review after implementation and acceptance evidence; archive only through an explicitly requested archive workflow.
