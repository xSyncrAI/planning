# Client intake oversight delta

## Purpose

Give organization owners persistent oversight of restricted client submissions and a race-safe boundary between pending access, accepted evidence and explicit reconciliation initiation.

## ADDED Requirements

### Requirement: Owner-only oversight authority
Inbox, submission inspection and revocation SHALL require a current owner session and active owner membership in the selected organization. Mutations SHALL require trusted Origin and session CSRF. Reviewer, viewer and client credentials SHALL grant no oversight access. Foreign and missing resources SHALL return indistinguishable 404 responses after organization authorization; missing credentials, forbidden authority and unavailable storage SHALL yield 401, 403 and 503 respectively.

#### Scenario: Other roles and organizations
- **WHEN** a reviewer, viewer, client or foreign-organization caller requests oversight
- **THEN** no client metadata or mutation is returned and the applicable safe denial is used

#### Scenario: Authority changes after preflight
- **WHEN** owner authority is removed before transaction authorization or a mutation lacks browser proof
- **THEN** the operation fails without exposing data or changing request state

### Requirement: Atomic pending-access revocation
An owner SHALL be able to revoke a pending request and invalidate all its outstanding challenges and upload sessions atomically. A repeated revoke SHALL return the same effective revoked state without duplicate transition events. Completed submissions SHALL remain immutable and a revoke of their consumed request SHALL return 409 request_closed without deleting evidence or its receipt.

#### Scenario: Multiple open tabs
- **WHEN** an owner revokes a pending request with multiple verified sessions
- **THEN** all sessions lose upload/finalization authority and restarting the API cannot restore it

#### Scenario: Repeat or completed request
- **WHEN** an owner repeats revocation or attempts to revoke a successfully submitted request
- **THEN** the former returns revoked state without a second transition and the latter conflicts while preserving submission history

### Requirement: Ordered closure and finalization
Revocation, expiry checks, upload admission and first finalization SHALL share one authoritative closure ordering. If revocation or expiry is effective first, no in-flight attempt SHALL create an accepted submission or usable evidence. If finalization commits first, the request SHALL stay consumed and only an authorized equal retry SHALL return its existing receipt. Failures SHALL NOT commit partial closure, submission or audit state.

#### Scenario: Revocation wins
- **WHEN** revocation takes effect while a client is transferring bytes or waiting to finalize
- **THEN** admission/finalization fails and staged bytes remain unusable and eligible for existing cleanup

#### Scenario: Finalization wins
- **WHEN** a first finalization commits before a competing revoke or second finalization
- **THEN** one submission exists, revoke returns request_closed, and only a valid equal replay returns the original receipt

#### Scenario: Transaction failure
- **WHEN** storage fails after a tentative request transition but before commit
- **THEN** no partial submission, session transition or revocation audit event becomes visible

### Requirement: Persistent client-labeled inbox
Owners SHALL list accepted submissions and inspect their bound client label, destination email, request/submission/batch IDs, received timestamp, file count, ordered document identities, safe filenames, independent security/normalization/disposition states and audit history. Pending, expired and revoked request states SHALL remain inspectable through request management. Reads SHALL NOT start processing or alter acceptance.

#### Scenario: Submission survives restart
- **WHEN** an owner returns after API restart to inspect a submitted request
- **THEN** the same submission/file identities and validation history appear with its client label and no invented reconciliation result

#### Scenario: Validation incomplete or failed
- **WHEN** files have pending or failed validation or deferred interpretation
- **THEN** inspection exposes those independent limitations and does not describe the submission as processing-ready

### Requirement: Bounded safe inspection
Inbox and audit collections SHALL use limit 1–100, default 25, and opaque continuation cursors bound to organization, collection and filters. Ordering SHALL be descending timestamp and UUID. Invalid cursors SHALL yield 422. Responses SHALL be correlated and no-store, excluding secrets, private paths, storage keys and raw document contents. Original retrieval SHALL retain existing evidence authorization.

#### Scenario: Cursor scope changes
- **WHEN** a caller reuses a cursor for another organization or filter
- **THEN** inspection returns safe 422 without data from the original scope

#### Scenario: Evidence remains protected
- **WHEN** an owner inspects a submission containing quarantined files
- **THEN** safe metadata appears without enabling unsafe content retrieval or exposing storage credentials

### Requirement: Explicit owner-start eligibility boundary
Accepted client submission SHALL NOT start reconciliation automatically. Owner-start eligibility SHALL require an accepted submission linked to immutable finalized included evidence with current successful security validation. Pending, revoked or unaccepted intake SHALL be ineligible. Used sessions on a successfully accepted submission SHALL NOT alone invalidate it. The eventual explicit analysis command SHALL additionally enforce processing readiness and current owner authority.

#### Scenario: Accepted and validated evidence
- **WHEN** an accepted submission has finalized validated membership but no owner start command
- **THEN** it remains awaiting explicit start with no analysis request or workflow dispatch

#### Scenario: Stale readiness or deferred extraction
- **WHEN** displayed readiness is stale or an included PDF still awaits extraction
- **THEN** authoritative start checks reject unsupported processing without partial publication or promotion of revoked intake
