# Design

## Context

See [proposal](proposal.md) for motivation and the [queue delta](specs/exception-queue-workspace/spec.md) for behavior. `frontend/src/app/App.tsx` has guarded intake routes but `/review` still uses `PlaceholderPage`. `frontend/src/intake/api.ts` demonstrates scoped, validated, abortable reads. `backend/src/case_models.py` and [CASES.md](../../../../backend/CASES.md) define available case projections; consumer contracts already include 036 candidate 7.2.0.

The list returns `items`, `next_cursor` and `next_url`, without totals. It has no per-row exception classification or summary endpoint. Detail includes header/state and bounded collection heads, but 057 only renders the header/state. Case GETs cannot produce cases. 036 is In Review (contract review remains pending), while 051 is Done. The design is warranted by the new grid dependency and session/navigation complexity.

## Goals / Non-Goals

**Goals:** Keep reads bounded, honor current authority and preserve useful navigation without persisting case response bodies. Make 057 independently inspectable before 058 or the 038 producer exists.

**Non-Goals:** Change business API contracts, introduce aggregation, produce cases or interpret evidence. Fetching detail per queue row, rendering embedded detail collections, original previews and mutation actions are excluded. Keep those extensions with 058 and its dependencies.

## Decisions

### 1. Dedicated case workspace within the existing shell

Add a case client and queue/header components under `frontend/src/cases/`, routed at `/review` and `/review/:caseId` inside the existing session and organization boundary. Reuse shared theme, authority context and invalidation mechanisms. Extend safe internal return-target handling narrowly for validated case UUID paths; account handoff need not preserve raw queue query/cursor data. Nested case routes keep Review queue current in navigation.

The read-only header shows invoice/supplier/PO, exact amount and currency, pack/version, revision, concurrency version, queue status, processing, freshness and current versus historical outcome. Missing accepted analysis says Not analyzed. Do not render an implied complete evidence/review workspace or disabled decision toolbar. The full 058 workspace can later replace this destination without changing queue links. Linking to the existing not-found page would fail case-opening acceptance; building 058 here would expand scope.

### 2. Community grid with a cursor adapter

Add `@mui/x-data-grid` Community during apply, select a release whose declared peer dependencies support this repository's installed React/MUI versions, and lock it in `package-lock.json`. If no compatible free release exists, stop and report the dependency conflict rather than upgrading the app stack or adopting paid components silently.

Use server pagination and custom external search/filter controls. Disable unsupported grid sorting, local filter menus, arbitrary page jumps and any selection actions suggesting bulk decisions. Use an unknown row total and explicit Next/Previous controls backed by actual cursor availability. Default page size is 25 with 25/50/100 choices, matching API bounds. Maintain visited cursor starts in transient navigation state; never concatenate all pages to compute totals. Going Previous refetches that page under live queue semantics. Refresh, filters and page-size changes clear the visited stack. A loaded-page count is labeled as such.

### 3. Query state and return context

Canonical queue URL parameters are `q,status,type,supplier_id,batch_id,limit,cursor`. Empty `q` is omitted; count Unicode code points and enforce the 200-character bound. Default status is `awaiting_review`; explicit All cases removes that filter. Provide all seven API statuses, all seven exception types, exact supplier identifier input and batch UUID input. Invalid or duplicate parameters get accessible recovery to normalized filters before fetching; never replay an invalid cursor in a retry loop. A 300 ms search debounce cancels superseded requests. Use history replacement for debounced text edits and history entries for explicit filter/page actions.

Keep a visited-cursor stack, initiating row ID and grid scroll offset in router history state, bound to session generation, organization and normalized filter fingerprint. Case opening carries a validated internal queue return descriptor. Back to queue and browser Back restore that context and refetch; restore row focus/scroll after rows load if the initiating row remains. If it disappeared, focus the queue heading and announce refreshed results. Do not cache row bodies in history state, localStorage or sessionStorage.

Reloading a queue URL preserves its valid filters and current cursor; if visited history is absent, Previous returns to the first page with a clear label. Reloading or directly opening a case without valid transient context returns to the default queue. On identity/organization invalidation discard transient history context; an organization change resets cursor and pagination before fetching under new authority. URL query data never grants permission. Validate the return descriptor against the internal review route and allowed fields, rejecting external paths, unexpected parameters and fragments. Preserve existing secret-handling rules.

### 4. Read client and isolation

Use same-origin cookies, no-store, correlation IDs, a bounded timeout and abort signals. Whitelist and validate rendered fields against consumer contracts, including enum values, organization identity and bounded continuations. Follow only same-origin continuation URLs with the expected scoped collection path and permitted query shape; never fetch an arbitrary URL supplied through router state or response data. Case identity in detail must match the route.

Key reads to session generation, organization and query/case ID, with cancellation and response-generation checks. Clear prior rows before rendering a new scope/query. 401 invokes the established session-ended handoff; 403 clears private case data and shows denial without claiming sign-out. 404 detail is generic not found. 422 invalid query/cursor and 409 conflict offer a deliberate restart preserving valid filters. Network, malformed or 503 responses show retryable unavailability, not empty success. Keep correlation references safe. No periodic polling or mutation retries are needed.

### 5. Mock alignment and truthful state rendering

Use the mock Review queue heading, warm panel, navy/terracotta palette, supplier/invoice identity, invoice amount, discrepancy/exposure and Open action. Replace the mock's inferred reconciliation-result column with explicit queue status and separate processing/freshness indicators because `CaseRow` does not expose issue summaries. The exception filter still queries server check classifications. Do not add N+1 detail requests to reconstruct a summary.

As accepted by the user on November 12, 2026, use count-free status controls and an unobtrusive aggregate-unavailable explanation in place of fabricated metrics/suggested reviews. Retain layout/theme cues without fixed batch, policy, currency or supplier values. New batch links to delivered `/batches` rather than simulating processing. Explain empty queues before 038 without promising an available Start analysis action.

Display decimal strings without binary-number conversion; use safe string formatting or preserve the exact decimal text. Display each currency explicitly; missing currency stays unknown. Null discrepancy says Not evaluated, not zero; null supplier says Unknown supplier. Show stale prior clearance as historical, and failed unchanged reruns alongside retained current outcomes. Reconciliation clearance never authorizes payment.

### 6. Verification uses persisted synthetic cases outside runtime

Unit/integration tests exercise client contract validation, cursor/filter composition, stale-response fencing, exact decimals, state combinations, navigation restoration and error recovery. Browser acceptance follows the disposable-project pattern in `scripts/verify_intake_workspace.py`, with a separate 057 harness that seeds synthetic persisted cases through test-only database setup adapted from `database.verify_cases`. It must not add a runtime seed endpoint, alter production intake lifecycle or reset the normal developer/demo database.

Include at least two tenants and more than one page of cases spanning pending, review, waiting, cleared, resolved, rejected, stale and failed-rerun states. Capture actual desktop and 390-pixel screenshots and keyboard evidence under `tasks/evidence/xSyncrAI-057/`. Confirm real empty-queue behavior before fixture seeding, real session/API reads, composed filters, next/previous and return behavior, URL refresh/history, viewer access, foreign-case denial and logout/organization-switch fencing. Browser request interception may induce network/503/late-response states; label those checks as fault injection. Assert no business mutations occur during queue/header browsing. These fixtures verify consumer behavior and do not satisfy 038 or integrated reconciliation acceptance.

## Risks / Trade-offs

- Unknown totals limit navigation to visited pages -> expose honest Next/Previous and Refresh, without arbitrary page jumps.
- Live cursor pages can change during review -> refetch on return and explain recovery when the initiating row is absent.
- Search/filter values in URLs remain in browser history -> never include credentials, evidence bodies or response payloads; clear transient private state on session changes.
- No ordinary case producer yet -> independently test a genuine empty queue and a disposable seeded queue; document the limitation.
- 036 candidate 7.2.0 review is pending -> keep the review obligation visible and run contract checks before acceptance; proposal does not approve that candidate.
- Narrow grids need horizontal space -> contain scrolling within a labeled grid region and verify keyboard operation and 390-pixel screenshots.

## Migration Plan

During apply, add/lock the compatible Community grid, deliver client/routes/components and checks, then update frontend usage documentation and 057 evidence. No database migration or persistent environment reset is required. Deploy with the existing 036 API/consumer contract combination. Rollback restores the prior frontend bundle and lockfile; persisted cases and evidence are untouched. Record dependency conflicts or changed API assumptions before deviating from this plan.
