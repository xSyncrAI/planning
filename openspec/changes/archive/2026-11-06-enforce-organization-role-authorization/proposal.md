# Proposal

## Why

xSyncrAI-013 must connect the delivered owner-session checks to organization-scoped business access before intake and case endpoints are introduced. Membership lookup and database RLS exist, but neither supplies a reusable HTTP permission boundary with transaction-bound session validation.

## What Changes

- Introduce reusable owner authorization and scoped business transactions, validating current session, membership and role before accessing records or files.
- Define baseline read/write permissions consistent with current RLS, deny upload-only credentials on owner/business workflow operations, and preserve existing CSRF and transport protections.
- Classify current routes explicitly and verify protection using test-only business routes plus real restricted PostgreSQL roles; require future record/file routes to inherit the boundary.
- Preserve credential-free health and existing sample diagnostics. The user confirmed this narrow exception during proposal planning; diagnostics confer no tenant access or business authority.
- Record integration obligations for later intake, case, file and durable workflow stories without implementing their endpoints or claiming their acceptance.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `tenant-identity-storage`: Add runtime owner permission, transaction authorization, route coverage and explicit public-diagnostic exception requirements to the existing tenant boundary.

## Impact

Targets `backend/src/apis/`, `backend/src/accounts.py`, `backend/src/database.py`, backend tests, database verification and additive restricted database helpers/migrations if necessary. Account/session and diagnostic wire contracts remain compatible. Business HTTP errors use shared envelopes; any new public shape requires the existing immutable contract publication process. No new UI, team administration, client-session issuance, business endpoint, durable worker or hosted gateway is included.

Story: [xSyncrAI-013](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-013--enforce-organization-and-role-authorization). Dependencies 012 and 008 are Done. Owning references: [accounts/intake](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md), [tenant spec](../../../specs/tenant-identity-storage/spec.md), [owner policy](../../../specs/owner-account-policy/spec.md), and [diagnostic spec](../../../specs/demo-connectivity/spec.md).
