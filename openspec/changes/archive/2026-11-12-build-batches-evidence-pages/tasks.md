# Tasks

## 1. Authorized persisted collection APIs

- [x] 1.1 Implement batch/document collection projections and stable scoped cursor pagination/filtering using existing app authority; verify with disposable PostgreSQL tests for ordering, boundaries, restart persistence, empty results, malformed cursors, tenant/role denial and foreign/missing batch equivalence. Inspect query plans/grants and add an explicit narrow app migration only if required, verifying upgrade/rollback if added.
- [x] 1.2 Expose collection GET routes and safe validated response models with no-store/correlation and independent validation/normalization/disposition fields; verify HTTP tests for auth/dependency errors, bounds, retained exclusions, absent unadmitted transfers and no private metadata.
- [x] 1.3 Publish the additive contract candidate with synchronized frontend/workflow copies and collection examples in backend/INTAKE.md and the HTTP contract guide; verify repository aggregate contract checks and preserve historical release snapshots.

## 2. Browser client, routes and persisted browsing

- [x] 2.1 Add the scoped business client, safe response/error handling, operation-local CSRF and bounded request lifecycle; verify tests for malformed data, 401 invalidation, 403 explicit recovery, timeouts and stale organization/session responses without mutation replay.
- [x] 2.2 Implement Batches, direct batch detail and Evidence library with pagination, batch filtering, attempt history and loading/empty/error states; update route/return-target allowlists and navigation tests to verify direct reload/back/forward and safe account handoff while other business pages retain placeholders.
- [x] 2.3 Connect current read/write roles and generation-bound lifecycle cleanup; verify viewer controls, switching, session expiry, late responses and hidden-page polling behavior. Document page URLs, limits and current intake-only scope in frontend/README.md.

## 3. Upload, validation and explicit finalization

- [x] 3.1 Implement named creation and accessible file chooser/drop zone with decimal byte/count checks, real multipart transfer progress and abort; verify client/component tests for unsupported selection, transfer-versus-admission distinction and safe failure behavior, including uncertain non-idempotent create recovery guidance.
- [x] 3.2 Preserve ordered File payload/key for explicit uncertain upload retries, require new keys for terminal failed attempts, and inspect persisted history after reload; verify lost-response, duplicate-click and mixed per-file validation cases without partial-admission claims.
- [x] 3.3 Display separate security/normalization states with bounded visible-page polling and reason-specific feedback; verify scanner outage, pending/retry, failed security, deferred PDF extraction and unsupported TXT normalization independently.
- [x] 3.4 Add complete explicit included/excluded selection and finalization confirmation, frozen receipt display and canonical-set retry identity; verify pending/active-transfer blocking, required failure acknowledgement, server-race 409 refresh, closed-batch uploads and lost-response receipt recovery. Document the closed-intake and retained-exclusion behavior in the frontend guide.

## 4. Safe original evidence and visual interaction

- [x] 4.1 Implement authorized content fetch, bounded allowed-type checks, PDF preview/fallback, inert TXT/EML and CSV attachment with sanitized names; verify markup remains text, HTTP errors never become previews and private Blob/text resources clear on close, switch and session invalidation.
- [x] 4.2 Match mock Batches/New batch/progress/Evidence library visuals with the approved intake labels; verify keyboard file selection/dialog focus/status announcements and desktop/390-pixel layouts with screenshots and no invented invoice counts, cases or reconciliation outcomes. Record scoped visual evidence and any limitations.

## 5. Integrated acceptance and delivery evidence

- [x] 5.1 Run backend make check, frontend check/build, aggregate contract checks and relevant disposable database intake/content/finalization regressions; record commands/results and platform limitations in the task record.
- [x] 5.2 Exercise the live synthetic-data browser flow from create/upload through real validation, mixed-failure exclusion/finalization, refreshed collection browsing and original retrieval; verify viewer/foreign-tenant denial, session/organization interruption and scanner outage, recording real observed evidence rather than mock outcomes.
- [x] 5.3 Update owning service/root documentation and task/backlog/index status from verified delivery; preserve outstanding prerequisite reviews, run backlog render/check, strict OpenSpec validation, local link checks and git diff --check, and present remaining review limitations.

## Workflow follow-up

- Await user review before any separately requested sync/archive workflow; planning and passing checks do not automatically archive or authorize a commit/push.
