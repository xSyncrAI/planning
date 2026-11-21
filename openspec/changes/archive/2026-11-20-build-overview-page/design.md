# Design

## Context

See [proposal](proposal.md) for motivation and agreed scope. [042 handoff](../../../../backend/SUMMARY.md) and `backend/src/summary_models.py` define the delivered 9.2.1 wire contract. Summary counts are strings (up to 20 digits), monetary values are signed decimal strings, attention has seven types and two status descriptors per type. No frontend summary client exists. `App.tsx` mounts the placeholder and connectivity panel at Overview. Case/intake workspaces already use disposable request scopes under the session boundary.

The [mock](../../../../mocks/index.html) supplies `overviewPage`, `stats` and `aside`: heading/New batch, four cards, attention list, suggested case and processing context. Its fixed month, Acme identity, USD sum, evidence explanation and policy/latest-batch metadata are simulations. The user accepted exact semantics, two-link drill-downs and an evidence-backed adaptation during exploration. Design is needed for cross-module routing and request-lifecycle safety.

## Goals / Non-Goals

**Goals:** Consume existing authority and aggregates; keep operational groups exact and distinct; bound candidate discovery; reuse existing queue/detail/intake behavior. Make all loading, partial-section failure and empty states reviewable.

**Non-Goals:** New API filters, migrations, queue union pagination, batch selection on Overview, full case workspace, priority scoring, live subscriptions, evaluation integration or the 069 acceptance orchestrator. No direct browser workflow calls.

## Decisions

### 1. Organization-only read with independent candidate state

Add a focused `frontend/src/overview/` client and workspace. Fetch `GET /api/v1/organizations/{org}/summary` without batch queries. Show selected organization, “All batches” and `scope.observed_at`; use `batches.total` and state counts in context. Do not fetch every batch/case to compute aggregates. Batch selection adds unnecessary URL and intake dependencies for this slice; the API remains capable of later batch views.

Summary and candidate have distinct loading/error states so an optional candidate outage cannot invalidate real summary totals. Explicit Refresh cancels/replaces both request scopes and clears their old values; retries can target the failed section. No polling or persisted private cache. A successful zero summary is “No invoice cases yet”, not “All invoices reconciled”.

### 2. Validate and project the wire contract

Follow existing scoped clients: same-origin credentials, `cache: no-store`, abort/timeout, safe errors/correlation and whitelist projection. Validate bounded JSON, expected organization and null batch, valid observation timestamp, count/amount formats, fixed groups/types, unique currencies and the exact two status descriptors per category. Enforce denominator/partition, review-union and amount-coverage consistency using integer-safe arithmetic; reject inconsistent responses rather than show partial counters. Reuse the pinned 9.2.1 examples in consumer checks without changing historical contracts.

Keep counts/amounts as strings. Use BigInt only for count invariants and string-based money rendering; never convert money or counts through Number. Show currency codes as returned even if they are not supported by Intl; wrap long codes and decimal strings. No cross-currency sum, guessed currency, exchange rate or precision rounding. An empty currency list with eligible excluded cases is unavailable value; zero eligible cases means no review value without a currency.

### 3. Cards plus explicit state context

Map mock cards to `cases.processing.completed` (“Invoices processed”), `cases.outcomes.auto_cleared`, `review_required.count`, and `amount_under_review.currencies` (“Invoice value under review”). State the invoice-case denominator and amount coverage close to values. Total invoice cases and all processing/freshness/outcome buckets remain inspectable in the sidebar/context section (a labeled disclosure is acceptable), without adding their overlapping groups together. Retain “Clearance never authorizes payment”. Do not infer a percentage or performance measure.

### 4. Use existing single-status queue URLs

Build allowlisted `/review?...&limit=25` URLs from validated descriptors, never navigate to a server-provided arbitrary URL. Show Awaiting review and Awaiting information links below combined review-required and each category count. Top-level counts for those statuses can come from `cases.outcomes`; category-specific per-status counts are absent and must not be invented. Show all seven types, including unsupported and processing, and explain case-per-type overlap. Use supported status links for current auto-cleared, pending, stale, human-resolved and rejected outcomes. Completed/failed processing and freshness are inspectable counts, not links to falsely equivalent status filters.

Alternative: add a review-union queue filter. Rejected because it changes a delivered API/queue contract and cursor semantics. Do not combine separate pages in the browser to simulate a union. Queue arrival is live and may differ from the earlier summary observation; no frozen parity promise. Existing case-to-queue return context remains intact. Existing account-handoff fallback to Overview is unchanged.

### 5. Ground the sidebar in bounded case discovery

Reuse `createCaseClient.list` with `status=awaiting_review&limit=25`, display only the first returned case, and never traverse continuations. Only on successful empty results query `status=awaiting_information&limit=25`; a failure is unavailable rather than a reason to silently skip to waiting cases. This is at most two bounded pages per refresh. Label “A case to inspect”, not highest-priority or recommended-next; server order establishes no business urgency.

Show supplier/invoice identity, exact invoice amount/currency, status and a “Inspect case” link to `/review/{id}`. Do not copy the mock's supplier-email explanation or manufacture PO/evidence rows. Case inspection already fetches current detail and grounded accepted analysis. Show “No current review candidate” only after both successful empty queries. Independent reads may race with summary; retain distinct status/observation copy and refresh behavior rather than imply transactional equivalence. Processing context uses summary state groups, not guessed pack/policy/latest-batch metadata.

Alternative: aggregate-only sidebar. It avoids case requests but drops the mock's case-opening interaction; bounded real discovery preserves that interaction without a ranking service.

### 6. Reuse protected navigation and intake creation

Mount Overview under existing `SessionBoundary`/`WorkspaceLayout`, keyed to selected organization and session generation/private authority epoch as appropriate to existing workspaces. Abort old requests on unmount, refresh and authority change; guard completions by current scope/generation. No summary/candidate objects enter persistent storage or state inspection history. 401 ends session; 403 clears both private sections and exposes existing authority recheck/denial behavior. Other failures stay retryable and never become zero totals.

The current batch dialog is local state in intake `Collection`. New batch on Overview navigates to `/batches` with a narrowly recognized transient creation intent in navigation state. Intake consumes it once, opens its existing dialog only for an owner, then clears the intent with history replacement. No new query parameter, return-target expansion or mutation on navigation; direct refresh/history does not repeatedly open it. Cancel preserves existing behavior and explicit submit retains CSRF/idempotency/uncertain-result handling. Hide owner creation action from reviewers/viewers even if existing intake currently treats reviewers as writable; do not broaden permissions.

Remove ConnectivityPanel from authenticated Overview; retain `/diagnostics`, existing public diagnostic execution and 060 expectations. Update tests/documentation that currently require the Overview placeholder/panel; do not change the quick connectivity command's intended coverage.

## Risks / Trade-offs

- Independent summary/candidate reads can observe changes at different times -> label operational observation, avoid ranking and frozen-snapshot claims, and re-read case detail on opening.
- Exact large values and up to 100 currencies can crowd cards -> render wrapping currency rows with coverage and verify 390-pixel overflow and keyboard use, never truncate totals to fit.
- Strict validation can expose drift as unavailable -> verify against pinned executable examples, malformed-response tests and real 042 summaries.
- Root/login tests currently expect the placeholder -> update shared fixtures to supply real summary responses and preserve existing session/error regressions.
- New batch intent can replay through history -> consume once and replace transient state; test cancel, back, reload and non-owner use.

## Migration Plan

Frontend-only rollout after checks against existing 9.2.1 summary/case APIs; no schema migration or contract activation. Rollback restores the prior frontend bundle and placeholder with persisted business records untouched. Update frontend usage and relevant current Overview references during apply; historical task evidence remains intact.

## Verification Approach

Unit/component coverage must exercise precision, coverage, partitions, invalid scopes/descriptors, authority races, both-status links and candidate fallbacks. Run Node 24 `npm run check` and `npm run build` in frontend. Add scoped browser acceptance following `frontend/acceptance/case-workspace.mjs`/`intake-workspace.mjs` patterns using disposable synthetic service fixtures: compare Overview to the real summary, follow both category status links into the real queue, open real candidate detail, test owner creation/cancel and direct navigation/history. Inspect desktop and 390-pixel layouts with keyboard and long-value coverage. Run existing relevant connectivity/session/intake/case acceptance regressions; broader 069 remains separate. Record commands, evidence and platform limits in the task record.

No blocking product question remains. Exact component composition and spacing can be refined during implementation within the mock hierarchy and requirements.
