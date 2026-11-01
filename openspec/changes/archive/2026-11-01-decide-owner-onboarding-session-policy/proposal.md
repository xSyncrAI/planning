# Proposal

## Why

xSyncrAI-009 must settle owner onboarding and session policy before account implementation stories can share a consistent access boundary. The user confirmed self-registration with email/password and Mailpit verification; session, recovery and transport defaults still need a reviewable decision record.

## What Changes

- Establish the owner account policy for registration, verification, recovery, opaque server-managed sessions, expiry, revocation and CSRF protection.
- Specify a loopback-only HTTP development exception and require HTTPS secure cookies outside that exception.
- Record email normalization, password-library choices and downstream acceptance obligations in the maintained account design during apply.
- Deliver a policy spike only: no account endpoints, UI, schema migrations, gateway deployment or dependency installation in 009.

## Capabilities

### New Capabilities

- `owner-account-policy`: Owner onboarding, verification/recovery and session/transport policy to be implemented by downstream account stories.

### Modified Capabilities

None. Existing tenant storage and shared HTTP requirements remain intact.

## Impact

Story [009](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-009--decide-owner-onboarding-and-session-policy), dependencies 005/008 (Done), and the [account design](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md) own the decision. Stories 010–015, 051/052 and later client intake consume it. Future backend work uses the existing PostgreSQL credentials, tokens, memberships and session tables; runtime hashing/throttling and transport configuration belong downstream. Immutable 008 releases and the diagnostic remain unchanged.
