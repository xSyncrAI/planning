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
