# Design

## Context

See [proposal](proposal.md) for motivation and [delta specs](specs/exception-queue-workspace/spec.md) for experience requirements. Current `frontend/src/cases/Workspace.tsx` uses MUI DataGrid, a status select, a dedicated Open column and return-focus logic keyed to `open`/column index 4. `query.ts` defaults to awaiting_review; `api.ts` validates a fixed query-key set and collection shape. Backend `case_inspection.py` validates a single status, binds cursors to filters and builds effective-state SQL. It has no matching total. Existing summary reads already provide batch scope, review totals and exact currency coverage; the frontend Overview parser currently assumes organization-wide scope.

The latest mock queue updates supersede older walkthrough references to status tabs. Existing 058 changes edit case detail in the shared workspace; preserve those behaviors while touching queue rendering.

## Goals / Non-Goals

**Goals:** Align cards, counts, query state, server pagination and row navigation without weakening current identity-scoped read lifecycle. Reuse existing summaries and effective business-state predicates.

**Non-Goals:** Review decisions, correction/rerun changes, 076 reconciliation-check cards, new processing behavior, AI requests, migrations or changing Overview's completed-processing definition.

## Decisions

1. **Add `cohort=review_required`, mutually exclusive with `status`.** Apply the effective OUTCOME expression to both awaiting_review and awaiting_information. Keep existing status literals unchanged. Repeated/comma-separated status expansion would complicate old URL validation; merging status pages would break ordering/counts. Include the selector in cursor bindings and continuation allowlists. Default `/review` becomes all cases (`limit=25`); existing explicit status links remain meaningful, with no combined card falsely pressed for one review status.

2. **Return additive `total_count` on collection pages.** Factor the authorized matching predicates once and use them for count and page queries, excluding the cursor predicate from the count. Use one read-only repeatable-read snapshot (or one statement with an independent aggregate that also returns zero for empty pages). Preserve timestamp/identity ordering and bounded rows. Serialize count as a decimal integer string. Retain safe timeout/unavailability behavior; do not return rows with a guessed count. Update response models, OpenAPI snapshots/examples, client projection and validators together. No count cache or unbounded client enumeration.

3. **Separate summary scope from table refinements.** Cards summarize the current organization plus optional batch; show that scope and observation time. Card clicks retain batch and page size and clear supplier, q, type, cursor and visited starts. Clear local search/supplier state and cancel pending debounce so old input cannot undo the reset. Search/type/supplier refine the table only; table heading and exact matching count disclose those refinements. Compare unrefined same-scope cohorts with summary counts in fixtures, without promising cross-request snapshot equality.

4. **Reuse the summary client with explicit scope validation.** Extend it to accept and validate optional batch identity, preserving existing Overview callers. Render four native button cards with `aria-pressed`; both review cards derive selection from the same cohort. Summary and page requests have independent abort/retry/error state, but share organization/session clearing. A 403 clears private content consistently. Summary failure leaves filters usable with unavailable values. Refresh refreshes both observations and restarts the queue. Reject late responses across scopes.

5. **Disclose count semantics instead of changing business meaning.** The mock's queue card “Invoices processed” selects all and displays total created invoice cases, with visible helper copy and completed-processing context; Overview retains its existing completed-processing metric. Auto-cleared uses current outcomes; amount under review uses exact invoice totals with per-currency coverage, reusing exact formatting without numeric coercion. Never treat `pending` (no accepted outcome) as the review cohort. Summary cards do not imply discrepancy, evaluation or payment authority.

6. **Keep DataGrid and move the native action to supplier.** Remove the Open column; split supplier/invoice identity as needed to match the mock's five-column table while retaining PO context, amount, exposure and state details. Use a native supplier button with an invoice-specific accessible name and one shared open function. A row handler accepts only unmodified primary clicks in noninteractive areas with no noncollapsed text selection; interactive targets are ignored. Native keyboard activation must not bubble into a second navigation. Replace hardcoded `open` focus and column index with supplier-action lookup/column identity; retain virtualized-row retry, focus-without-scroll and missing-row announcement. A whole-row tab stop is unnecessary because the supplier action supplies keyboard access.

7. **Use scoped state styling within the established theme.** Alternating rows and mint hover/focus-within with a teal leading accent follow the mock independently of the global indigo palette. A queue-scoped badge variant gives only awaiting_review the amber halo/dot 2.4-second animation; waiting remains static blue with text/icon. Completed, stale and processing-pending states do not pulse. Disable animation via prefers-reduced-motion. Keep processing, stale/historical and unknown-value details visible. Avoid a global Chip style change that would affect other workspaces.

## Risks / Trade-offs

- Exact counts can cost more than page reads -> reuse predicates, retain statement budgets and inspect representative query plans; return unavailable on timeout rather than partial counts.
- Live summary and page reads can disagree -> show observation scope/time and live-read copy; Refresh both, without claiming an atomic cross-endpoint snapshot.
- Card title differs from Overview's meaning -> explicit total-created and completed context; test the unfinished-case example.
- Virtualization, selection and native actions can cause duplicate opening or lost focus -> targeted real-browser round trips and component regressions, including returning to later pages.
- Shared workspace edits can conflict with 058 -> isolate queue helpers/presentation where useful and run existing detail/correction/history/rerun regression suites.

## Migration Plan

No database migration is expected. Ship backend additive query/count contracts first, then the frontend requiring them. Until that API is available, show safe unavailability rather than guessed totals. For rollback, restore the frontend first; old clients can ignore the additive count. Roll back backend only after cohort callers are removed. Refresh clears incompatible saved cursors safely while retaining valid filters.
