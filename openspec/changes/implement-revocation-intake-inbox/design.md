# Design

## Context

See [proposal](proposal.md) for motivation and [requirements](specs/client-intake-oversight/spec.md) for behavior. Backlog dependencies 028/032 are To Do and have no task records or active changes. `backend/src/apis/__init__.py` registers no client-intake routes. `backend/src/authorization.py` provides transaction-bound business authorization, but baseline READ/WRITE permits non-owner roles, so oversight must narrow it. `backend/src/apis/intake.py` and `backend/src/intake.py` implement owner batch inspection/finalization; `intake_collections.py` supplies bounded collection patterns. `database/verify_provenance.py` uses upload-request fixture rows, which are not a delivered invitation lifecycle.

The maintained tenant-identity-storage and owner-evidence-intake specs already cover scoped authority, client one-time submission and frozen evidence. Existing schema contracts in [data model](../../../docs/architecture/xSyncrAI-PostgreSQL-Data-Model.md) include request/submission/file relationships. Inspect the delivered 028/032 migrations before extending them; do not create parallel client tables. The archived [038 design](../archive/2026-11-19-submit-immutable-analysis-requests/design.md) supports only owner-origin evidence; future client-origin analysis requires explicit integration with this accepted-submission/revocation interface.

## Goals / Non-Goals

**Goals:** One durable authority for request closure and accepted submission identity, owner-only oversight, safe inspectable readiness and explicit downstream integration.

**Non-Goals:** Implementing invitation/code/session creation or client submission (028–032), React pages (055/056), analysis request publication (038), dispatch/import (039), payment or policy decisions. No automatic invocation of workflow demo endpoints. 033 supplies start eligibility; it cannot claim the complete integrated start experience before 038/055 delivery.

## Decisions

### 1. Extend prerequisite request authority

Before coding, verify delivered 028/032 routes, schema, idempotent receipt behavior and lock order. Stop if absent or incompatible. Reuse their single request row and organization-consistent submission/document links rather than adding an independent revoked flag or trusting browser status. This avoids two competing lifecycle authorities.

### 2. Narrow the existing authorization boundary

Use the shared owner-session route machinery and transaction-bound database authorization, with an explicit current `owner` role requirement for reads and writes. Preserve exact Origin/CSRF checks, safe errors and no-store responses. Recheck permissions on repeats. Generic business WRITE alone is insufficient because it permits reviewers.

### 3. Serialize closure using the request row

Use the same request-row lock as 032 for revoke, first finalization and final upload admission. Acquire shared authority locks first, then the request row, then dependent batch/submission/session records in one documented order across all paths; reconcile the concrete order with delivered prerequisite code before apply. Recheck server-time expiry and closed state under the lock. Do not hold it during streamed file transfer.

For pending requests, atomically record revocation, invalidate outstanding challenges/sessions and append one secret-free audit transition. Repeated revoke returns existing revoked state. A submitted request returns `409 request_closed`; accepted evidence is never retroactively deleted. An expired unsubmitted request can be marked revoked without reviving access. Client admission/finalization rechecks closure after transfer, leaving denied bytes non-admitted for existing cleanup. Consumed request/session status must still allow only 032's authorized equal receipt replay, never new admission. Rollback covers all database state; private bytes retain existing recoverable staging semantics.

An optimistic preflight-only check was rejected because it permits finalization after revocation. Separate application mutexes were rejected because they do not coordinate processes/restarts.

### 4. Extend request inspection with an inbox projection

Reuse 028's planned owner `GET /api/v1/upload-requests` and `POST /api/v1/upload-requests/{id}/revoke` route family with explicit organization selection. Add `GET /api/v1/client-submissions` and `GET /api/v1/client-submissions/{id}` for accepted-only collection/detail and `GET /api/v1/client-submissions/{id}/events` for bounded audit history. Collection requests require `organization_id`, optional `batch_id` and `request_id`; detail/mutations require organization selection too. Adopt 028's delivered organization selector consistently if its concrete encoding differs, documenting that mechanical adaptation before implementation.

Use default 25/max 100 keyset pages, timestamp/UUID descending and scope-bound opaque cursors. Detail contains safe submission summary and ordered document metadata; event history is separate to avoid unbounded responses. Reuse existing document count caps and reject foreign filters with scoped 404. Include bound client label/email, request/submission/batch identity, received time, counts, independent validation/normalization/disposition states and safe reason codes. Never include tokens, digests, raw bytes or storage paths. Do not add direct file-serving paths; link existing protected evidence access by document identity.

The mock's `clientRequestsPage` has request status, Revoke, client-labeled filename lists and an inbox saying validation/review is pending. These inform the projection and 055 UI handoff. Real safety/normalization states come from server records, not mock flags. The mock lacks an operative analysis-start control here; the maintained explicit-start requirement is supplied by 038 and surfaced in its UI story, not replaced with mock automatic processing.

### 5. Publish an eligibility interface, not an alternate start endpoint

Provide a transaction-level application integration operation that resolves accepted submission/request/batch/finalized document membership under the same closure protocol. Return stable submission identity and safe eligibility reasons. Require current owner authority at actual start. Accepted-and-consumed is distinct from revoked-before-acceptance; consumption of upload sessions is expected and cannot invalidate a committed submission.

Security-ready finalized membership is necessary but not sufficient for analysis. Independent normalization/extraction readiness remains visible; 038 performs its additional processing checks and immutable publication atomically. Inbox reads and client finalization create no cases, analysis requests or outbox work. Use a focused database integration probe to prove this interface and its locking without implementing 038. Later 038 acceptance must prove real explicit start; do not mark that integrated behavior delivered from a probe alone.

## Risks / Trade-offs

- Missing 028/032 implementation → hard apply gate; retain To Do planning status and dependency chain.
- Deadlocks across batch/request locks → reconcile shared lock order with prerequisites and exercise both race orderings with real PostgreSQL barriers.
- Misreading consumed as revoked → explicit accepted-submission identity and regression coverage for legitimate receipt replay/start eligibility.
- Stale readiness metadata → treat inbox as descriptive; recheck authority, closure and validation at mutation time.
- New metadata surface → owner-only filtering and denied-role/cursor/storage-failure tests; never relax content policy.

## Migration Plan

1. Verify delivered 028/032 acceptance and concrete lock/schema/route contracts. Stop implementation if unmet; do not synthesize prerequisites or reduce scope.
2. Add only necessary application migrations, scoped runtime grants and indexes after comparing prerequisite schema. Retain foreign-key/RLS and workflow/evaluation isolation. Update catalog/migration verification if schema changes.
3. Ship API/eligibility integration and contract snapshots together; test with disposable synthetic organizations, current owner sessions and real PostgreSQL concurrency.
4. Verify restart/replay, rollback, denial, protected content and no automatic workflow activity. Update accounts/intake route documentation and 055/038 handoffs with concrete references.
5. Roll back route exposure/code first; preserve submissions, audit and evidence. Reverse additive migration only on disposable development data after compatibility checks, never by deleting accepted production history.

## Open Questions

No unresolved product decision blocks planning. Concrete prerequisite module names and organization-selector encoding remain mechanical integration details to record once 028/032 are delivered; incompatible lifecycle semantics require a plan update before coding.
