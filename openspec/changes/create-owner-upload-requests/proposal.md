# Proposal

## Why

Story xSyncrAI-028 is the first missing boundary for secure client intake. The schema already contains clients and expiring invitation digests, but no owner API can create or inspect an invitation. This slice is independent of the optional Anthropic work in PR #8 and of business-pipeline orchestration.

## What Changes

- Add owner-only create, list and detail endpoints under an explicitly selected organization.
- Bind each invitation to one distinct client identity, destination email, organization, existing staging batch and creator. Return a cryptographically random token only at creation; persist its SHA-256 digest and a server-computed 24-hour expiry.
- Create the client, request and identifier-only audit lineage atomically through a narrow database function. Do not grant general application INSERT access to invitations.
- Bound and scope pagination to the creating owner. Report active, expired, revoked or submitted status without exposing secrets on reads.
- Publish additive HTTP contracts and automated service/database checks.
- Do not send email, exchange tokens, create client sessions, accept files, revoke requests, build UI, call providers or change analysis policy. Those remain their existing downstream stories.

## Capabilities

### New Capabilities

- `owner-upload-requests`: Owner-bound invitation creation, private metadata reads and safe secret handling.

### Modified Capabilities

None.

## Impact

Application API modules, app_0016 migration/catalog, HTTP release 8.3.0 and synchronized consumer snapshots, service guide, task 028 and backlog status. No changes to existing backend behavior, frontend source, workflow source or PR #8. Dependencies 013, 022 and 026 are delivered on main but remain In Review; this slice does not close their acceptance.
