# Owner upload requests (028)

This slice creates and privately inspects invitation metadata. It does not yet
send email, exchange invitation tokens, create upload sessions or accept client
files. Those belong to 029–035; owner/client pages remain 055/056. Nothing here
changes analysis eligibility, approves an exception or authorizes payment.

## Setup and authority

Use the normal backend environment and explicit database migration tooling to
apply `app_0016`. Startup does not migrate. Existing client/request/audit tables
are reused; the migration adds one narrow creation function and its helper-role
grants. It adds no general application INSERT permission on invitations.

Every route below uses current session and selected-organization authorization.
Only an active **owner** role is allowed; general reviewer/viewer read permission
is insufficient. Metadata reads additionally require `created_by` to equal the
caller, including when another owner belongs to the same organization. Mutations
require the existing exact trusted Origin and session-bound `X-CSRF-Token`.
Responses and safe correlated failures use `Cache-Control: no-store`.

## Create

`POST /api/v1/organizations/{organization_id}/upload-requests`

```json
{
  "batch_id": "00000000-0000-4000-8000-000000000001",
  "client_name": "Synthetic Client",
  "destination_email": "recipient@example.test"
}
```

The batch must already exist in that organization and remain staging. Foreign or
missing batches return the same 404; closed batches return 409. Client names are
trimmed, nonblank and at most 200 characters with no control characters. Email
syntax is normalized without sending mail or claiming mailbox verification.
Unknown fields, caller-supplied lifetimes/secrets and invalid inputs are rejected.

201 returns request/client/organization/batch/creator identifiers, client name,
destination email, status, creation/expiry timestamps and `invitation_token`.
The 43-character token is generated from 32 random bytes and returned only here.
Only its SHA-256 digest is persisted. Expiry is 24 hours from the server timestamp.
The client, request, identifier-only audit event and intake lineage commit in one
transaction; an audit failure rolls all of them back.

**Keep the creation response private.** No working client-link page is delivered
by 028. Future UI must put an invitation token in a URL fragment, never a query
string. A repeated POST creates a new invitation, not an idempotent replay. A lost
creation response cannot recover its token from this API; revocation/reissue UI
and policy remain downstream.

## Read

- `GET /api/v1/organizations/{organization_id}/upload-requests`
- `GET /api/v1/organizations/{organization_id}/upload-requests/{request_id}`

Neither read returns the raw token or digest. Detail access to another owner's
request returns the same 404 as a missing ID. List defaults to 25 rows, accepts
`limit=1..100`, optional `batch_id` and an opaque `cursor`, and returns `items`
plus `next_cursor`. Cursors are bound to organization, creator and batch filter;
changing that context or supplying duplicate/unknown query parameters returns
422. Pagination is by descending creation time and UUID, not offset.

Status derives from server state: submitted, otherwise revoked, otherwise expired
when expiry has been reached, otherwise active. Historical metadata stays visible
to its creating owner. These states do not establish an upload implementation.

## Verification

From the repository root with Docker available:

```sh
backend/.venv/bin/python -m database.verify_upload_requests
```

It provisions only its own disposable PostgreSQL target, runs explicit migrations
and exercises the actual guarded HTTP routes, digests/expiry, permissions,
cross-owner/organization denial, pagination, audit rollback and historical states.
It uses synthetic `.test` recipients and makes no email or provider calls. Unit
and HTTP-boundary tests also run in the backend's ordinary `make check`.
