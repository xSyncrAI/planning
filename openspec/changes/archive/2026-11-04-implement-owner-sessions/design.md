# Design

## Context

See [proposal](proposal.md) for motivation and [session requirements](specs/owner-account-policy/spec.md) for observable behavior. Story 012 depends on delivered 010/011. The [account design](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md) owns the adopted eight-hour session and abuse policies.

Current `backend/src/apis/accounts.py` exposes pre-login CSRF, registration and verification only. `AccountStore` calls narrow security-definer functions as `xs_auth`; transactions clear pooled context. `PasswordService` provisions bounded Argon2id hashes but has no verification method. app_0001 already supplies users, credentials, memberships and owner_sessions; app_0003 adds pre-login contexts; app_0004 adds durable verification send events. None supplies session-bound proof or login limits. Current HTTP release is 2.0.0. Existing database verifiers exercise real restricted roles, rollback, concurrency and migration/catalog parity.

## Goals / Non-Goals

**Goals:** Establish reusable owner identity and membership checks, keep password work outside transactions, make login concurrency and crash behavior deterministic, preserve existing pending-account and diagnostic behavior, and provide APIs usable by the later UI.

**Non-Goals:** Build UI, organization switching UI, recovery, invitation authority, business route authorization coverage or workflow authentication. Story 013 must apply the new checks to its record/file routes and enforce mutation-time membership within their transactions; passing me alone never authorizes a later business write. Existing mock workspace/client flows remain references for 051/052, with owner account screen design explicitly deferred to 052.

## Decisions

### 1. Explicit HTTP boundary and reusable checks

Add POST `/api/v1/auth/login`, POST `/api/v1/auth/logout`, and GET `/api/v1/auth/me`. Login input is exactly email/password; normalize email as registration does and preserve password bytes/Unicode input. Bound body size to the existing 64 KiB maximum and accept passwords of 15–128 Unicode characters without applying the provisioning blocklist again. Malformed input uses safe 422 errors. Use SecretStr and existing manual safe validation so request values do not enter error details.

Login returns `{status: "authenticated", expires_at: <UTC timestamp>, csrf_token: <proof>}`. Me returns `{user: {id, display_name, email}, expires_at, memberships: [{organization_id, organization_name, role}]}` using canonical UUIDs and only active memberships, sorted by organization id. No selected organization is inferred from a cookie or request. A valid identity can have an empty membership list. Logout returns `{status: "logged_out"}`. All responses, including errors, use no-store and correlation headers. Use 401 unauthenticated, 403 forbidden/email_verification_required, 422 validation_error, 429 rate_limited and 503 dependency_unavailable in the shared envelope; register endpoint-specific error components where the current catalogue lacks a code.

Implement a reusable authenticated principal resolver checking database time, revocation, user enabled/verified state and credential version each time; provide an organization-scoped variant checking current active membership. Me exercises the first, database acceptance tests exercise both. Do not turn the credential-free health/demo into protected business routes. Alternatives: browser-decoded JWT identity would introduce stale authority and cannot replace revocable database checks; a synthetic current-account placeholder would not verify the delivered boundary.

### 2. Three short database transactions around bounded password work

1. After Origin/pre-login proof and input validation, admit an attempt under ordered email/IP bucket locks. Persist an attempt id and admission time before returning the candidate user id, password hash and credential-version snapshot through a narrow auth-only function. Unknown identities receive no real hash. This lookup grants no membership or workspace authority.
2. Release the database connection. Verify with the existing Argon2id configuration in a threadpool using the same bounded local semaphore as provisioning. Unknown users perform verification against a fixed valid dummy hash of the same cost; disabled and pending users also perform password verification. No raw password is sent to PostgreSQL. Do not automatically rehash/change credentials in this story. Capacity exhaustion yields safe 503; its committed reservation remains conservative until window expiry.
3. Finalize exactly once under the same bucket lock order, then user and pre-login context locks. Recheck the attempt is unresolved and less than 15 minutes old, the candidate identity/hash version is unchanged, the user is enabled/verified and the pre-login proof is still live. Success atomically inserts the session and proof digest, consumes the pre-login context and removes only this reservation. Failure records the attempt as failed without issuing authority; correct credentials for a pending enabled user return verification-required only after this protected verification. Credential changes during hashing fail generically, never reuse an outdated result. A duplicate/expired attempt cannot issue a session.

Return the cookie only after successful commit. If response delivery fails, an unreachable server session expires normally; this is preferable to cookie issuance before durable state. Correct login does not require membership because the identity is global; organization authority always requires membership separately. Use the user credential version as the canonical session fence and verify consistency with the password credential version; 014 must advance them atomically when changing the password.

### 3. Durable reservations close the concurrency gap

Add a login-attempt table with random id, normalized email, trusted source IP, admitted_at and unresolved/failed state, indexed by email/time and IP/time. Use database `clock_timestamp()` after acquiring locks. Every admission checks rows newer than now minus 15 minutes and counts both unresolved and failed attempts. Fixed lock order is login-email then login-IP, with separate namespaces from verification. If either bucket already has ten entries, reject before hash work. Retry-After is the ceiling of the later of the two bucket-release waits, clamped to 1–900 seconds; do not disclose which bucket bound the request.

Successful finalization deletes only its own reservation; failures remain timed from admission. Crashed, overloaded and abandoned attempts count conservatively until the same window ends. No background lease can free a still-running attempt early, and finalization past that boundary is rejected. Ten concurrent unknown/wrong attempts therefore fill all slots before an eleventh hash can run. Bounded explicit cleanup removes only rows outside the window. Completed failure and unknown-user responses remain generic. Reuse `source_ip` and explicit trusted proxy configuration from 011; arbitrary forwarded headers cannot choose a bucket.

Alternatives: process-local counters fail across restart; checking then recording only after hashing overshoots under concurrency; keeping database locks across hashing consumes connections and creates long transactions. Reservations can temporarily throttle valid credentials behind in-flight attempts, an intentional conservative extension of the ten-failure policy documented in the delta.

### 4. Opaque sessions and CSRF rotation

Generate separate 32-byte session and CSRF secrets with `secrets`, storing SHA-256 digests only. Add a proof_digest column to owner_sessions. Use constant-time proof comparison and strict token/cookie parsing consistent with pre-login handling. Existing rows without bound proof cannot acquire authenticated mutation authority; migration rollout revokes them and backfills an inert digest before requiring proof_digest NOT NULL. Absolute expiry is database issuance time plus eight hours and never updates on reads/bootstrap. Cookie Max-Age is at most the remaining lifetime.

Owner cookie names and flags follow the adopted policy: `__Host-xs_owner` with Secure, or `xs_owner_local` only with explicit local/test loopback HTTP; both host-only, HttpOnly, SameSite=Lax, Path=/. Reject duplicate/ambiguous owner security cookies. Owner and pre-login/upload authorities never substitute for one another.

Extend GET `/api/v1/auth/csrf` to validate trusted Origin or the existing exact-origin Referer bootstrap fallback first. With a valid owner session, generate a new proof and atomically replace its digest without extending expiry; return the existing `{csrf_token}` shape. Without valid owner authority, retain the existing 15-minute pre-login flow, clearing an invalid owner cookie where appropriate. No account/business action occurs on bootstrap. The latest owner proof wins across tabs; callers recover a stale proof via bootstrap and retry only after receiving the 403, with business retry semantics owned by the future endpoint. Keep proofs only in page memory. This avoids plaintext proof storage and makes reload recovery possible.

Login consumes its pre-login context and clears that cookie. An authenticated browser logs out before switching accounts; login accepts only pre-login proof. Registration/verification retain their pre-login contract. Logout requires a valid owner session, exact Origin and matching bound proof, atomically revokes it and clears the owner cookie with matching flags/path; invalid sessions return 401 and can clear stale cookies, but persistence outage returns 503 without claiming revocation or clearing the only usable cookie. Other independently issued sessions survive logout. Pre-login or another session's proof cannot log out the target. No signed client-side SessionMiddleware or refresh tokens are introduced.

### 5. Least privilege, migration and contract compatibility

Use a new app_0005 migration rather than edit historical DDL/migrations. Grant xs_auth execution only on credential lookup/admission, finalization, session validation/proof rotation, logout and bounded cleanup helpers. Fix security-definer search paths, revoke PUBLIC execution, keep table access with the existing gate boundary and forced RLS, and expose no unrestricted account write operation. Password hashes returned solely to the auth backend are never public profile data. Workflow and evaluation privileges remain denied. Update migration catalog snapshots, baseline/head expectations and role verification alongside the migration.

Create additive HTTP candidate 2.1.0 against CURRENT 2.0.0 using existing contract export/compatibility tooling; retain immutable prior releases and planned business schemas. Include cookie security metadata, CSRF headers, safe errors, Retry-After and example owner context. The existing publisher advances CURRENT/consumer copies to the candidate; this does not promote its review state. Retain the candidate manifest until review, following the existing release procedure. Account dependencies remain opt-in for startup; startup never migrates. Update account setup/cleanup and HTTP owning documentation when implementation delivers the behavior, not during planning.

## Risks / Trade-offs

- Shared proxy IP throttles unrelated local owners -> retain the explicit documented 011 peer-IP default and test trusted forwarding separately; do not silently trust headers.
- Account/IP lock contention or Argon2 saturation -> short fixed-order transactions, bounded hashing, safe 503 failures and conservative reservations.
- CSRF refresh in one tab invalidates another -> document latest-proof behavior for 051/052; bootstrap recovers without renewing owner expiry.
- Request revocation races -> recheck state at issuance and each authentication boundary; 013 must check membership inside the business transaction rather than reuse stale me output.
- Throttle reservations briefly deny valid credentials -> keep the adopted rolling window, no permanent lockout, bounded Retry-After and controlled-clock tests. Uniform error bodies and dummy verification do not claim constant end-to-end timing.
- Downgrade discards live authentication state -> guard downgrade, require explicit operator intent and force fresh login after rollback/re-upgrade; preserve pending identities and memberships.

## Migration Plan

1. On disposable PostgreSQL, test fresh-to-head and app_0004-to-app_0005 upgrade, catalog parity, real-role grants and guarded downgrade/re-upgrade. Never reset persistent developer data for verification.
2. Apply app_0005 explicitly before deploying session-aware backend code. Revoke preexisting owner sessions, install proof storage/attempt tables/functions and verify only narrow grants are available. Old registration/verification APIs continue operating.
3. Run focused password/API tests, migration/role/concurrency verification, aggregate HTTP compatibility and existing backend/workflow/frontend checks as applicable. A controlled clock tests expiry without production time-bypass endpoints.
4. Use an isolated Compose environment and real synthetic verified owners to exercise cookie login/me/logout through the frontend proxy, restart persistence, trusted source-IP behavior and secret-free logs. Browser account pages remain pending 052; HTTP automation is not UI acceptance.
5. If rollback is needed, stop new auth traffic, revoke sessions, deploy compatible code and use the documented guarded downgrade. Losing throttle history must be an explicit local maintenance event; normal restart/deploy never resets limits.

## Open Questions

No blocking product decisions remain for proposal review. Exact verifier helper names and test fixture locations can follow existing repository conventions during apply without altering these contracts. All runtime verification remains pending.
