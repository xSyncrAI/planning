# Tasks

## 1. Summary consumer and exact values

- [x] 1.1 Add the scoped summary client using the existing 9.2.1 contract, bounded validation, whitelist projection, timeout/abort and safe errors; verify valid pinned examples plus malformed, wrong-scope, invalid descriptor, inconsistent partition and 401/403/503 responses in focused client tests.
- [x] 1.2 Add exact count/decimal presentation and coverage mapping; verify counts beyond safe Number precision, negative/long decimals, mixed currencies, missing amount/currency overlap, zero review and wholly excluded value cases without fabricated zero totals.
- [x] 1.3 Document the summary consumer and organization-only scope in frontend documentation; verify endpoint, units and coverage notes against backend/SUMMARY.md and keep the independently pinned contract check passing.

## 2. Overview presentation and lifecycle

- [x] 2.1 Replace the Overview placeholder with mock-aligned heading, four cards, all seven attention categories and inspectable processing/freshness/outcome context; verify component tests for real denominators, stale clearance, failed unchanged rerun, no cases and overlapping categories.
- [x] 2.2 Add explicit Refresh/retry and isolated summary/candidate states under the session boundary; verify delayed-response tests for org/session/identity changes, superseded refresh, logout, 401/403, malformed data, dependency outage and no old values appearing as current after failure.
- [x] 2.3 Remove the Overview connectivity panel while preserving public /diagnostics; update route/session/login fixtures and frontend/current usage documentation, verifying root/direct navigation, heading/current navigation, public diagnostic and existing connectivity regressions.

## 3. Queue, case and intake actions

- [x] 3.1 Add two labeled status links for review-required and each attention category, plus matching outcome links; verify all generated URLs with the existing queue parser and component navigation tests, including no invented status union, per-status category counts or processing-to-outcome mapping.
- [x] 3.2 Add bounded server-ordered candidate discovery and real case inspection links; verify first awaiting-review item, successful-empty waiting fallback, both-empty state, failure without fallback, independent section failure and no cursor traversal or invented evidence/ranking.
- [x] 3.3 Connect owner New batch to the existing intake creation dialog using a consumed transient intent; verify cancellation makes no mutation, explicit submission retains existing protections, and history/reload/non-owner cases do not replay or bypass authority. Document the navigation handoff alongside the intake behavior.

## 4. Integrated acceptance and review evidence

- [x] 4.1 Add and document scoped disposable-service browser acceptance using existing frontend acceptance patterns; verify real summary-to-Overview parity, both review-status/category queue links, candidate detail, owner batch creation/cancel and read-only role behavior on synthetic fixtures. Keep 069's broader orchestrator separate.
- [x] 4.2 Run desktop and 390-pixel visual/keyboard review against the Overview mock, including long exact values/currency labels, focus, loading/errors, direct refresh and back/forward; record screenshots and observations without private or real business data.
- [x] 4.3 Run frontend Node 24 npm run check and npm run build plus relevant session/intake/case/connectivity acceptance regressions; record exact commands/results, service setup and platform limits, and resolve failures before handoff.
- [x] 4.4 Validate the OpenSpec change, generated backlog, scoped Markdown links and whitespace; update tasks/xSyncrAI-053.md, its index and exact story status/owner consistently with verified implementation evidence while preserving dependent-story states.

## Workflow follow-up

- Present implementation evidence for user review before a separately authorized sync/archive.
- Do not commit, push or start the broader 069 workflow without authorization.
