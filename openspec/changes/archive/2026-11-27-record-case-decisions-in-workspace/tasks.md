# Tasks

## 1. Decision reads and eligibility

- [x] 1.1 Add typed decision-context and receipt adapters using existing 040 routes and published limits; verify valid/legacy examples, malformed identities, bounded cursors, safe errors and authority loss with adapter tests.
- [x] 1.2 Add owner eligibility and explicit cross-page issue selection with independent action booleans and whole-analysis blocker display; test stale contexts, page drift, partial price/quantity selection, unsupported/input blockers, selection limits and reviewer/viewer inspection without writes.
- [x] 1.3 Add bounded immutable receipt inspection and activity entry points; test actor IDs, rationale/basis, evidence IDs, legacy unavailability, page conflicts and historical-versus-current labels, and document these limits in frontend/README.md.

## 2. Reviewed mutation and recovery

- [x] 2.1 Add decision preparation/review with explicit kind, scope, authority basis and rationale; test Unicode bounds, request-more case/issue scope, case-wide rejection, duplicate retention refusal, cancel/edit and exactly one dispatch from keyboard or click.
- [x] 2.2 Implement frozen-command retry with fresh CSRF and receipt correspondence validation; test lost/malformed responses, exact replay after version advancement, changed-command prevention, definite conflicts, uncertain abandonment and unmount/reload guidance.
- [x] 2.3 Fence private state and responses by active case/session/organization authority; test revoked access, role changes, late responses and no automatic retry or navigation, preserving established correction/rerun recovery tests.
- [x] 2.4 Separate saved receipts from fresh current state and invalidate dependent case views after commit; test partial/full resolution, rejection peer-staleness notice, waiting state and successful save with failed refresh. Document explicit retry and non-messaging/non-payment behavior in frontend/README.md.

## 3. Save and next and accessible interaction

- [x] 3.1 Add server-ordered post-save discovery preserving validated queue filters and page size while restarting cursors; test changed membership, partial decision staying in the queue, skipped waiting/current cases, explicit status/cohort filters and direct-link default return.
- [x] 3.2 Bound discovery to ten pages per search action with explicit continuation/cancel/restart and receipt-preserving read retry; test exhaustion versus pause/error, candidate state races and absence of repeated mutations. Document ordering and continuation behavior.
- [x] 3.3 Implement focus restoration, announced save/error states and responsive review/receipt views; test keyboard cancellation, pending dispatch focus, surviving-control focus cancellation and pagination errors, with desktop/390px screenshots checked against the mock.

## 4. Integration and review evidence

- [x] 4.1 Run frontend typecheck, lint, tests, contracts:check and build, plus strict selected-change validation and backlog consistency; record exact commands/results and existing warnings in a scoped 058 evidence note.
- [x] 4.2 Exercise the exact-head UI against compatible API/app_0028-or-later in a disposable synthetic stack: partial/full resolution, missing-input refusal, stale reject/request-more, duplicate rejection then explicit rerun and retention, uncertain same-command retry, receipt/history persistence and queue navigation. Use deterministic workflow mode and verify peers are not silently resolved; record desktop/390px keyboard/browser evidence and cleanup.
- [x] 4.3 Obtain independent exact-head review of contract use, retry/authority fences and browser flows; record findings and fixes in the 058 task/evidence record without marking full 058 complete or closing the separate rerun review gate without its evidence.

## Workflow follow-up

- Full 041 revision/run viewers, evidence-link editing and complete story acceptance remain separately planned 058 work.
- Merge, deployment to retained targets, synchronization and archival are separate explicitly requested workflows.
