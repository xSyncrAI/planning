# xSyncrAI-028 — Create owner-managed client upload requests

| Field | Value |
| --- | --- |
| Status | In Review — implementation and local checks complete; draft PR requires independent review |
| Owner | Hao Huynh |
| Dependencies | 013, 022, 026: delivered on main, still In Review |
| OpenSpec change | [create-owner-upload-requests](../openspec/changes/create-owner-upload-requests/proposal.md) |
| Pull request | [#9 (draft)](https://github.com/xSyncrAI/planning/pull/9) |
| Base | main `53683770f5c3c647366ae1435a0282f69a7739cd` (backend implementation base `265a036`) |

## Delivered boundary

Implements the existing [028 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-028--create-owner-managed-client-upload-requests). See the [API guide](../backend/UPLOAD_REQUESTS.md) and [design](../openspec/changes/create-owner-upload-requests/design.md) for commands, security choices and explicit downstream boundaries.

Owner-only creation binds a distinct client/email/org/staging batch and creator,
returns a 32-byte-random token once, and atomically persists only its digest,
server-controlled 24-hour expiry and identifier-only audit lineage. Private,
bounded metadata reads require the creating owner. No email, client session,
upload, UI, provider call or payment/business decision is activated.

Selected under Hao's instruction to continue an independent task while 070 is
under review. No published 028 branch/PR was found at selection. Unpublished
teammate work is not observable. PR #8 and its branch are separate work; no 070
implementation is included here.

## Verification

- Backend base checks after exact source materialization: **446 passed, 1 skipped**.
- New model/HTTP-boundary suite: **34 passed**. Covers owner-only access,
  session/Origin/CSRF denial, bounded bodies, input validation, digest-only DB
  dispatch, secret-free read projections and creator/org/filter-bound cursors.
- PostgreSQL **18.6, Linux/amd64**, native temporary server with SCRAM and UTF-8:
  standard provisioning/Alembic to app_0015 and its catalog check passed; generated
  app_0016 catalog changed only one function and capability ACLs; standard
  app_0015 → app_0016 migration and both catalog checks passed.
- Actual owner HTTP routes and runtime database login passed creation,
  digest/24-hour expiry, cross-owner/organization denial, pagination,
  submitted/revoked/expired states, membership revocation, and injected audit
  failure rolling back all client/request/audit writes. Helper EXECUTE grants and
  absence of general application INSERT authority were checked.
- Temporary PostgreSQL was stopped after verification. Docker/Compose was not
  used; the committed disposable Docker harness reuses the same acceptance body.
- HTTP release **8.3.0** is an additive candidate; old releases are preserved.
  Synchronized workflow/frontend files are contract snapshots only.
- Final backend `make check`: format/lint clean, **480 passed, 1 skipped**, and
  application contract checks passed. Root aggregate contracts passed; strict
  OpenSpec validation and backlog consistency passed. Candidate publication is
  not approval.

## Review and limitations

Independent implementation/security review remains required. No browser UI is
part of this API story. Creation is non-idempotent and the raw token cannot be
recovered after a lost response; delivery/reissue/revocation remain downstream.
The broader shared database role remains a trusted backend capability; public
read routes additionally enforce creator equality. Other owners cannot inspect
these invitations through this API. No merge or archive is performed here.

## Cursor correction after independent review

The independent review supplied by Hao reviewed exact head `ce0bcae` against
main `5368377` and reported one new P2: non-string UUID keys in a decoded cursor
escaped validation as `AttributeError`, producing an uncorrelated HTTP 500.

- Reproduced before fixing through the guarded HTTP route: of 12 new cases,
  five UUID-key types (integer, object, array, boolean and float) returned 500;
  the seven other cases were existing valid rejection controls. The same
  integer UUID reproduced HTTP 500 with actual PostgreSQL 18.6/runtime authority.
- Fix: require both timestamp and UUID keys to be strings before parsing and
  normalize defensive `AttributeError` failures to `422 invalid_intake`.
- All 12 HTTP regressions assert the exact correlated error envelope, echoed
  correlation header, `Cache-Control: no-store` and no collection query. The real
  PostgreSQL acceptance body also exercises all 12 cases and preserves valid
  pagination and unchanged row counts.
- Focused invitation suite: **46 passed**. Final backend `make check`: format
  and lint clean, **492 passed, 1 skipped**, application contracts passed. Root
  aggregate contracts, strict OpenSpec and backlog consistency passed. Database
  migration/catalog and HTTP release 8.3.0 are unchanged. The native PostgreSQL server was stopped after the passing run.
- This is the author's fix and verification; independent re-review remains
  pending. No merge, archive, provider call or email send is performed.
