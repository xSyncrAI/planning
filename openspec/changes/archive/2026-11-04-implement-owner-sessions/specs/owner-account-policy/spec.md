# Spec Delta

## ADDED Requirements

### Requirement: Owner login HTTP contract
POST /api/v1/auth/login SHALL accept email and password under pre-login CSRF, trusted Origin and transport protection. Successful login SHALL return 200 with status authenticated, expires_at and csrf_token, and issue only a protected owner cookie. Invalid credentials SHALL return 401 unauthenticated without disclosing identity existence. Responses SHALL use no-store and the shared safe error envelope on failure.

#### Scenario: Normalized login and exact password
- **WHEN** a verified enabled owner supplies valid credentials with email case/outer whitespace variations and valid browser proof
- **THEN** login succeeds using the complete untrimmed password and issues a fresh session, without returning its secret in JSON

#### Scenario: Unknown or disabled account
- **WHEN** login names an unknown user, supplies a wrong password or names a disabled user
- **THEN** it returns the same generic 401 error with no session; unknown identities perform dummy adaptive-hash verification

#### Scenario: Correct password for pending account
- **WHEN** a pending enabled owner supplies the correct password
- **THEN** login returns 403 email_verification_required without workspace authority; incorrect credentials never receive that disclosure

#### Scenario: Unsafe or malformed request
- **WHEN** Origin or pre-login proof is missing/invalid, or a protected request has malformed or oversized input
- **THEN** browser-protection failures return 403 forbidden before attempt/account mutation, and protected malformed input returns 422 validation_error without submitted values

### Requirement: Atomic session issuance and credential fencing
Successful login SHALL generate 32 random bytes for a fresh opaque session, persist only its SHA-256 digest and enforce eight-hour absolute expiry using database time. Issuance SHALL recheck verified/enabled user state and the credential version used for password verification atomically. Sessions SHALL NOT renew automatically or provide remember-me, and SHALL grant no upload authority.

#### Scenario: Password or account state changes during login
- **WHEN** credential version advances or the user becomes disabled after password verification starts but before issuance
- **THEN** no session is issued from the outdated authentication result

#### Scenario: Independent logins and expiry boundary
- **WHEN** two valid logins establish sessions and database time reaches one session's expires_at
- **THEN** secrets differ, each session has its own fixed lifetime, and the expired session fails even if its cookie remains

### Requirement: Current owner context and reusable authentication
GET /api/v1/auth/me SHALL return user id, display name, display email, expires_at and active memberships with organization id, name and role. It SHALL validate session expiry/revocation, verified/enabled user state and credential version on every call. Organization-scoped authentication SHALL additionally require current active membership. Missing or invalid owner authority SHALL return 401 unauthenticated with no-store.

#### Scenario: Membership and user state change
- **WHEN** membership is revoked or the user is disabled/unverified or its credential version changes after login
- **THEN** me reflects only active memberships or rejects invalid identity, and organization-scoped checks deny the revoked organization without trusting browser claims

#### Scenario: No active organizations or foreign authority
- **WHEN** a valid owner has no active memberships, or an upload/pre-login token is presented as an owner token
- **THEN** the owner receives an empty memberships list with no organization authority, and foreign tokens receive 401

### Requirement: Session-bound browser proof lifecycle
Login SHALL consume its pre-login context and issue fresh session-bound CSRF proof. GET /api/v1/auth/csrf SHALL return a fresh proof bound to a valid owner session when present, otherwise retain the existing pre-login bootstrap contract. Bootstrap SHALL require trusted browser context and no-store; it SHALL NOT extend owner expiry. Unsafe owner operations SHALL require exact Origin and matching session proof.

#### Scenario: Login rotates authority
- **WHEN** login succeeds and the caller reuses its old pre-login cookie/proof or a proof from another session
- **THEN** these proofs cannot authorize an owner mutation or reuse the consumed pre-login context

#### Scenario: Reload and multiple tabs
- **WHEN** a trusted browser with a valid owner cookie bootstraps proof after reload
- **THEN** it receives a new proof without receiving the owner secret or extending expiry, and the prior session proof is invalidated

#### Scenario: Cookie and transport integrity
- **WHEN** login sets an owner cookie or a request supplies ambiguous duplicate security cookies
- **THEN** the cookie is host-only HttpOnly SameSite=Lax Path=/ using __Host-xs_owner with Secure, or xs_owner_local only under explicit local/test loopback HTTP; ambiguous owner cookies grant no authority

### Requirement: Current-session logout
POST /api/v1/auth/logout SHALL require trusted Origin and session-bound CSRF, revoke the current session server-side and clear its cookie with matching attributes before returning 200 with status logged_out. Other sessions SHALL remain valid. Invalid or expired sessions SHALL return 401 unauthenticated; browser-protection failures SHALL return 403 forbidden. Database failure SHALL NOT report successful revocation.

#### Scenario: Replay and session isolation
- **WHEN** logout succeeds and the old cookie is replayed while another independent session is used
- **THEN** the replay is rejected and the independent session remains valid

#### Scenario: Unsafe logout or persistence outage
- **WHEN** logout lacks matching Origin/proof or revocation persistence is unavailable
- **THEN** no successful logout is reported; responses use respectively 403 forbidden or 503 dependency_unavailable without secrets

### Requirement: Concurrent durable login limits
Login SHALL admit no more than ten failed or unresolved attempts per rolling 15-minute window in each normalized-email and trusted source-IP bucket. Admission SHALL be shared and atomic across processes before password work. Success SHALL release its reservation without erasing other failures. Interrupted attempts SHALL remain counted until window expiry and SHALL NOT later issue sessions. Throttling SHALL return 429 rate_limited with Retry-After from 1 through 900 seconds.

#### Scenario: Concurrent unknown and known identities
- **WHEN** more than ten failing logins race on one email or source IP across processes, including case variants and unknown users
- **THEN** at most ten attempts are admitted in that bucket, and remaining requests receive the same throttled response regardless of account existence

#### Scenario: Restart, interruption and rolling boundary
- **WHEN** a process exits after admission, another process retries, or the 15-minute boundary is reached
- **THEN** committed reservations survive restart, expired reservations cannot finalize sessions, and slots become available when their window ends

#### Scenario: Successful login and source spoofing
- **WHEN** an admitted login succeeds or an untrusted peer supplies forwarding headers
- **THEN** success releases only its own reservation, and spoofed headers cannot change the authoritative source-IP bucket

### Requirement: Restricted session persistence and safe diagnostics
Session operations SHALL use narrow auth capabilities without runtime direct account-table writes, DDL, table ownership or row-security bypass. Passwords, hashes, owner/CSRF secrets and cookies SHALL NOT enter responses except designated cookie/proof channels, logs, audit or workflow. Missing persistence SHALL yield safe 503 errors while diagnostic startup remains database-independent and never migrates.

#### Scenario: Real restricted login and isolation
- **WHEN** authentication runs through a real restricted database login
- **THEN** granted operations work while unrelated account writes, role escalation and workflow/evaluation access remain denied

#### Scenario: Dependency failure and secret capture
- **WHEN** account storage or password-verification capacity is unavailable, including during login finalization
- **THEN** the API returns 503 dependency_unavailable without issuing authority, health/demo remain available and captured API/proxy/workflow logs contain no submitted or generated secrets
