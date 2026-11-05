# Proposal

## Why

Owners can register, verify and sign in, but cannot recover a forgotten password. [xSyncrAI-014](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-014--implement-local-password-recovery) completes the backend account foundation needed by the planned 051/052 browser prototype.

## What Changes

- Add protected recovery request and confirmation APIs, generic account-neutral request responses, and real local Mailpit reset links.
- Issue purpose-bound, digest-only, single-use tokens with 30-minute expiry and replacement on resend.
- Atomically change the password, advance both credential versions, consume reset tokens and revoke every owner session; require fresh login afterward.
- Persist request cooldown/email/IP limits and bounded confirmation-attempt admission across processes/restarts.
- Reuse current password, browser transport, Origin/CSRF, restricted database and diagnostics conventions; add explicit migration, cleanup, contracts and verification.
- Keep account pages in 052, the authenticated shell in 051 and organization-route coverage in 013. The updated mock informs the recovery UX; its five-character password minimum remains preview-only, while real recovery retains the maintained 15–128-character policy.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `owner-account-policy`: Add recovery API, durable abuse-control, private email, atomic reset and session-revocation requirements under the existing account policy.

## Impact

Targets the application account router/store, password service reuse, Mailpit transport, an additive app_0006 migration after session migration app_0005, database verifiers, contract candidate after current 2.1.0, and owning account documentation. Dependencies 011 and 012 are Done. No new external provider or hashing dependency is planned. Existing registration/verification/login contracts, historical migrations/releases and database-independent health/demo behavior must remain intact. Planning leaves 014 To Do; no runtime or frontend implementation is included in this proposal.
