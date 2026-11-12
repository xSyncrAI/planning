# Design

## Context

See [proposal](proposal.md) for motivation and scope. `backend/src/apis/intake.py` exposes create, detail, documents upload and finalize, but no collection GETs. `backend/src/intake.py` already projects safe validation/normalization and receipt metadata. `backend/src/apis/evidence_content.py` serves verified original bytes. `frontend/src/app/App.tsx` maps every workspace destination to a placeholder, while `session/runtime.ts` provides membership selection and guarded session invalidation. The current account client is auth-specific and its ten-second request timeout is unsuitable for bounded multipart transfer.

The maintained owner-intake, evidence-validation, evidence-content-access and workspace-navigation specs govern existing controls. Architecture prose contains older implementation-status snapshots; current code/task evidence establishes delivered behavior. No existing mutation, content security or normalization contract changes are needed.

## Goals / Non-Goals

**Goals:** Recover persisted intake across reloads, expose current authorized state, isolate asynchronous work by session/organization, and make finalization an explicit user decision.

**Non-Goals:** New workflow execution, fabricated case metadata, unbounded collection reads, generic upload infrastructure, persisted browser credentials/file bytes, or an evidence parsing engine. No new frontend dependency is required.

## Decisions

### 1. Add collection reads to existing application-owned intake

Add GET `/api/v1/organizations/{organization_id}/batches` and GET `/api/v1/organizations/{organization_id}/documents` through `OwnerRouter` with read permission and transaction-bound current authority. Query only the selected organization under existing application capabilities/RLS; do not use an administrative connection. Use set-based joins/projections rather than calling full batch inspection once per collection row. Reuse safe validation/normalization response models and reason handling, including live validator dependency feedback consistently with batch detail.

Return `{items, next_cursor}`; default limit 25, maximum 100. Order by `(created_at DESC, id DESC)` and fetch limit+1. A versioned, length-bounded encoded cursor carries the timestamp/UUID boundary and collection/org/filter scope. Strictly validate types and scope; cursors confer no authority, and every query independently authorizes and filters. Reject malformed/scope-mismatched cursors with safe 422. No total-count or snapshot promise: new records can appear on refresh, and mutable status reflects the current read. This avoids both a growing offset and full-dataset aggregation.

Batch rows contain the fields specified in the collection delta. Document rows join admitted occurrence membership to batches, status summaries and receipt membership, with disposition `unfinalized`, `included` or `excluded`. Never list unadmitted temporary files. A batch_id filter is checked through scoped batch lookup first so foreign and missing selectors share 404. Display all admitted documents, including failed/excluded evidence, so history remains discoverable. Treat collection status only as a hint; the content endpoint rechecks current policy, integrity and authority.

Existing batch inspection remains the source for attempt history and finalization receipt. Existing grants/indexes are inspected during implementation; use existing SELECT authority where sufficient. Add only explicit scoped grants/indexes in a reviewed app migration if needed. No tables or backfill are planned.

### 2. Route-backed pages inside the existing session boundary

Replace only `/batches` and `/evidence` placeholders and add `/batches/:batchId`. Keep batch selection in the route and library batch filtering in `?batch_id=`. Pagination cursors remain in page memory; reload starts at the first page with the URL's batch filter. Validate selectors; route parameters never confer authority. Extend the account return-target allowlist only for safe recognized detail URLs/filter forms, rejecting external, unknown and token-bearing targets.

Use Material UI components and the existing palette/layout. Match mock Batches cards/list, New batch modal/drop zone/progress, and Evidence library list. User-approved adaptation changes the lifecycle labels to Create batch, Upload files, Finalize intake, View files and Inspect evidence. Show real filenames, byte sizes, states and batch names, not invented supplier/invoice/review counts. Other destinations retain their honest placeholders. No runtime sample-run/reset controls are added and the prototype itself need not be rewritten.

### 3. Scoped intake client and lifecycle ownership

Add a business API client rather than overloading auth-specific `createSessionClient`. Use same-origin credentials, no-store, safe validated response models, correlation IDs, bounded request deadlines and current in-memory CSRF proof acquired through the existing auth endpoint for each explicit mutation. Handle business-specific error codes; do not surface raw server strings. A 401 clears private context through the shared session runtime; a 403 offers revalidation/proof recovery with explicit retry, never automatic mutation replay. Other errors preserve useful safe feedback without claiming success.

Use per-session/organization request generation and AbortControllers. Page unmount, session checking/error, logout, identity replacement and organization switch stop polling/transfers, clear file selections/operation identities/private results, and release previews. A late response must match its generation before changing state. Viewer controls are read-only; server permission remains authoritative for owners/reviewers too.

Polling uses one request at a time, approximately every two seconds while visible and work is pending, with bounded backoff up to 30 seconds on dependency failures; pause when hidden, stop on terminal status/unmount, and provide explicit refresh. Resume through session revalidation. No synthetic completion percentages for scanner/parser work.

### 4. Separate upload transport, validation and finalization

Create batch with an explicit submit, then route to its persisted detail; inspect the list after an uncertain create response before offering another create (batch creation has no idempotency contract). Use native XMLHttpRequest for multipart upload progress and abort, wrapped by the same request-generation and safe-error behavior. Report byte transfer percentage only when computable; otherwise show activity. Browser checks enforce decimal byte limits, count and supported declarations for feedback; server scan and structural validation decide safety. Do not set multipart Content-Type manually.

Keep selected File objects and one generated upload key in operation-local memory. Disable duplicate submits. An uncertain upload retry retains exactly the ordered files/key; a terminal failed admission uses an explicitly started new attempt/key. Inspection after a reload explains receiving/admitted/failed attempts; no automatic reconstruction of a prior upload or browser storage of file bytes/keys. Aborting transfer does not promise that the server failed to commit.

Show validation and normalization separately. Once inspection has at least one safe document, no active initial transfers or pending validations, require the user to acknowledge each terminal security-failed exclusion. Submit every admitted document exactly once across included/excluded sets. Explicit confirmation explains closed admission and retained exclusions. Hold finalization key and canonical sets for an uncertain retry while the page remains active. After reload inspect the receipt; do not invent or replay a new finalization identity. Server 409 refreshes state and gives actionable feedback. Ready is a receipt-backed intake status only.

### 5. Preserve safe content presentation

Fetch content under the current generation so HTTP denials can be handled before presentation. Validate the allowed response media type/disposition and bounded byte size before creating a short-lived Blob URL. Render PDF in a scoped preview with a download fallback; display TXT/EML via escaped text with no HTML insertion; download CSV as an attachment using a sanitized filename. Never use document filename/MIME as authority or convert EML to HTML. Show errors separately from evidence. Revoke Blob URLs and clear text on close/unmount/session or organization invalidation; do not retain evidence in Redux inspection history, local storage or a service-worker cache.

An already delivered authorized download cannot be recalled; no UI lifecycle rule claims to revoke bytes the user has already received. Prefer the managed preview over an unmanaged long-lived browser tab for private view cleanup.

## Risks / Trade-offs

- Collection listing extends API surface → test tenant isolation, current role/session denials, cursor bounds and safe projections against disposable PostgreSQL, not only mocks.
- Blob preview retains bounded evidence in memory → cap to the existing 10,000,000-byte file bound and release promptly; PDF browser support varies, so retain download fallback.
- Slow validation/dependency outages → show current states and reason-specific feedback with bounded polling; normalization never gates safe originals or finalization independently.
- Concurrent admissions/finalizers or lost responses → keep server idempotency semantics and immutable receipts; reinspection resolves uncertainty without silent replay.
- Prerequisite stories 022/023/025 remain In Review → preserve their review statuses and report outstanding prerequisite review in delivery evidence.

## Migration Plan

1. Implement additive collection routes and contract models with authorization/database verification; publish the next compatible contract candidate using repository tooling and synchronize consumers without editing historical snapshots.
2. If a narrowly required grant/index migration is identified, verify upgrade/rollback in disposable databases and apply explicitly before the API deployment. Ordinary startup never migrates.
3. Deploy API before the frontend pages; an old backend returns actionable unavailable/error feedback rather than sample fallback data.
4. Roll back frontend destinations to the previous build and remove additive API reads if necessary; existing uploads, receipts and originals remain intact. No destructive data migration is planned.

## Verification approach

Run backend `make check POETRY=.venv/bin/poetry`, frontend `npm run check` and `npm run build` under the documented Node 24, aggregate HTTP contract checks, relevant disposable-database collection/tenant tests and existing intake/content/finalization regressions. Add meaningful component/API tests for response validation, uncertain retries, explicit exclusion and stale generation handling. Exercise a live synthetic-data browser flow through upload, real security validation, mixed-failure finalization, refreshed browsing and original retrieval. Include viewer/foreign-tenant denials, scanner unavailable, session expiry/switch while requests run, inert EML text, CSV download, keyboard controls, and screenshots at desktop and 390 pixels. Do not claim workflow/reconciliation coverage from this intake evidence.
