# Proposal

## Why

xSyncrAI-010 turns the approved owner onboarding policy into persisted registration so verification and session stories can build on real accounts. The database and API scaffolds exist, but no runtime path can atomically create an initial user and organization.

## What Changes

- Add email/password registration that atomically creates an unverified user, password credential, organization and owner membership, with neutral duplicate responses and rollback on failure.
- Add a narrowly granted PostgreSQL registration capability through a new application migration; preserve existing RLS and immutable migration history.
- Add Argon2id password handling, a versioned offline blocklist, and measured hashing settings.
- Deliver the pre-login CSRF bootstrap and account transport guards necessary for registration, reusable by story 012.
- Publish additive HTTP contracts and document local restricted-auth configuration and verification evidence.
- Keep email delivery/verification (011), login/session authority (012), broader authorization (013), recovery (014), and account pages (052) outside this change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `owner-account-policy`: Add executable registration API, restricted persistence, password provisioning and pre-login CSRF requirements beneath the existing policy.

## Impact

Story: [xSyncrAI-010](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-010--implement-owner-registration-and-organization-creation). Dependencies 006 and 009 are Done. Policy authority: [accounts and intake](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md#owner-accounts).

Affected implementation areas are the backend routers/configuration/contracts, password dependencies and data, application Alembic history, database verification, and local Compose capability wiring. Existing health/demo routes remain database independent. No workflow service business logic or UI is added. The mock lacks owner onboarding screens; that recorded reference gap belongs to 052. Planning does not change the story from To Do.
