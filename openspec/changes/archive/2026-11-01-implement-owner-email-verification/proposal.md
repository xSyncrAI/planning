# Proposal

## Why

Story xSyncrAI-010 creates pending owner accounts, but owners cannot yet prove mailbox control. [xSyncrAI-011](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-011--verify-owner-email-through-the-local-inbox) delivers the verification API and real local email needed before owner login and protected client requests.

## What Changes

- Add protected verification request/resend and confirmation APIs, purpose-bound 24-hour tokens, atomic replacement/consumption, and durable send limits.
- Deliver server-generated links through private Mailpit, with recoverable pending accounts after delivery failure.
- Reuse pre-login CSRF, exact trusted Origin and local transport policy; preserve registration responses and database-free diagnostics.
- Verify that unverified accounts retain no organization authority. Login/session and client-request HTTP enforcement remain downstream responsibilities.
- Explicit user decision: API/email only. Story 052 owns the verification landing page, fragment handling, explicit confirmation action, resend UI and accessible result states. The email link destination is a future UI contract, not a delivered page in 011.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `owner-account-policy`: add executable verification API, persistence, delivery, throttling and diagnostic requirements under the adopted account policy.

## Impact

Backend account routes/store/configuration, additive application migrations and restricted auth helpers, Compose Mailpit configuration, HTTP contract candidate release and verification harnesses. No frontend implementation, workflow changes, external provider integration, recovery or owner sessions. Dependencies 007 and 010 are Done. Owning policy: [accounts and intake](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md); delivery tracking: [011](../../../../tasks/xSyncrAI-011.md) and [052 handoff](../../../../tasks/xSyncrAI-052.md).
