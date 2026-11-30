# Workspace shell stability: headed Chrome evidence

Captured on 2026-11-29 against the local demo stack (synthetic owner `owner@alder-demo.test`,
org Alder Demo Supply) with installed Google Chrome, headed. The demo backend predates
745afcc, so the batch AI usage panel shows "unavailable" there; it does not affect these checks.

- **Before:** c21b3a5 frontend image.
- **After:** this branch. The route, history and session-end probes ran on the rebased branch
  (3bba0ff). The OS-level refocus probe ran on the same shell code before the rebase; the rebase
  changed no shell file (only the intake import for main's AI usage panel).
- Non-GET API requests were blocked in every probe. Raw traces, screencast frames and scripts
  are kept in the local evidence bundle; they are not committed.

## Files

- `review-queue-click-auth-400ms-250ms.png`: one frame 250 ms after a sidebar click to Review
  queue, with `/auth/me` delayed by 400 ms. Before: sidebar links, heading and page replaced by
  skeletons. After: public labels and the destination heading in place; private content still
  withheld (organization and identity are skeletons).
- `filmstrip-review-queue-auth-400ms-before-after.png`: the same transition, +30 ms to +1000 ms.
- `route-comparison.md`: per-step tables for Overview → Batches → batch detail → Review queue →
  case → Back/Back/Forward → tab return → app switch → keyboard → same-page recheck.

## Refocus (raw CDP on installed Chrome, real tabs and app switches, no focus emulation)

| Scenario | Before | After |
| --- | --- | --- |
| R1 sidebar click 50 ms after returning from another tab | lost | navigates |
| R3 CDP sidebar click that refocuses the window after an app switch | lost | navigates |
| R5 OS (CGEvent) sidebar click that refocuses the window | first click lost, second works | first click navigates |
| R6 scrolled to 600 px, switch tab and back | scroll 0 | scroll 600 |
| R4 OS click on page content ("View files") that refocuses the window | lost | **still lost** (see limitation) |

Same results with `/auth/me` at +0 ms and +400 ms.

## Session end (real API, only the browser's `/auth/me` answer replaced)

| Case | Private text while held | After | Queued sidebar click | Back |
| --- | --- | --- | --- | --- |
| Revoked (401) | none | `/login`, "session has ended", frame removed | dropped | restores nothing |
| Expired (`expires_at` in the past) | none | same | dropped | restores nothing |

## Review fix: queued navigation scoped to its history entry and authority (5ed5919)

Headed installed Chrome against the real demo API. `/auth/me` was held by the probe; for the
second case only the browser's view of the held answer was changed to another user with the
same membership. "Before" is 207b0ff; "after" is 5ed5919 (both combined with PR #23).

| Case | Before | After |
| --- | --- | --- |
| History /batches → /evidence, held Client requests click, then Back before the check completes | ends at /clients | stays at /batches |
| Held Client requests click on /evidence, check confirms a different user with membership | ends at /clients | stays at /evidence (second user's identity shown) |
| Held Client requests click on /evidence, same user, same history entry (first-click recovery) | /clients | /clients |

Route/history probe (`/auth/me` +400 ms) and session end (revoked, expired) re-run on 5ed5919:
unchanged (labels 6/6, heading kept, private text withheld, queued click dropped). The Review
queue now loads slightly past the fold (footer 839→870 on S4/S6/S8); identical on 207b0ff.

## Review fix: press begun before Back and released after it (re-review)

Headed installed Chrome, real demo API, `/auth/me` held by the probe. On /evidence (history
/batches → /evidence) a foreground check is pending; press down on the held Client requests row,
go Back to /batches, release on the same row while the new check is still pending (2 checks
pending at release), then let both checks finish.

| Case | 81227d7 | Fix |
| --- | --- | --- |
| Press across Back, released while the /batches check is pending | ends at /clients | stays at /batches |
| Click, then Back before the check completes | /batches | /batches |
| Normal first-click recovery (same user and history entry) | /clients | /clients |
