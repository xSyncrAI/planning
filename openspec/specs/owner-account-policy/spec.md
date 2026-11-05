# owner-account-policy Specification

## Purpose

Define the owner account and session policy that downstream xSyncrAI account stories implement. Story 009 records policy decisions and verification obligations; it does not deliver runtime authentication.

## Requirements

### Requirement: Self-registration and global identity
Owners SHALL self-register with name, organization name, email and password. Registration SHALL atomically create the global user, credential, organization and owner membership. Email identity SHALL trim surrounding whitespace and lowercase the complete address without provider-specific alias rewriting; the display address SHALL be preserved.

#### Scenario: Duplicate normalized identity
- **WHEN** registration repeats an existing email with different case or surrounding whitespace
- **THEN** no second identity, organization or credential is created and the response does not disclose account existence

#### Scenario: Partial failure
- **WHEN** organization or membership creation fails
- **THEN** registration rolls back all new account records

### Requirement: Verification and recovery
Owner verification and recovery SHALL use separate-purpose, single-use random tokens delivered through local Mailpit. Verification SHALL expire after 24 hours and reset links after 30 minutes. Resending SHALL invalidate prior tokens of that purpose. Unverified users SHALL have no workspace authority, and reset SHALL require subsequent login.

#### Scenario: Reuse or wrong purpose
- **WHEN** an expired, consumed, replaced or wrong-purpose token is submitted
- **THEN** it cannot verify an account or reset a password

#### Scenario: Reset success
- **WHEN** a valid reset token changes the password
- **THEN** token consumption, credential-version advancement and revocation of all owner sessions are atomic

### Requirement: Password handling
Passwords SHALL contain 15–128 Unicode characters, support spaces and paste, remain untrimmed, and be stored only as adaptive hashes. Common or compromised passwords SHALL be rejected using a versioned offline blocklist. Composition rules and routine password expiry SHALL NOT be required.

#### Scenario: Password input preservation
- **WHEN** a password includes leading or trailing spaces
- **THEN** verification uses the complete original value and neither logs nor responses disclose it

### Requirement: Revocable owner sessions
Login SHALL issue a fresh opaque owner session with an eight-hour absolute lifetime and no automatic renewal or remember-me option. Every protected request SHALL check expiry, revocation, user status, verification, credential version and active organization membership. Logout SHALL revoke the current session. Owner and upload sessions SHALL confer separate authority.

#### Scenario: Expired or revoked session
- **WHEN** a protected request uses an expired, revoked or outdated-credential session
- **THEN** authentication fails even if the browser still retains its cookie

#### Scenario: Membership revoked
- **WHEN** a logged-in user loses organization membership
- **THEN** subsequent access to that organization is denied without relying on the cookie's organization claim

### Requirement: Browser transport and CSRF
Owner session secrets SHALL travel only in host-only HttpOnly SameSite=Lax cookies with Path=/ and no Domain. Secure SHALL be required except in an explicit local/test loopback HTTP profile. Account mutations SHALL require exact trusted Origin and bound CSRF proof. Proof bootstrap SHALL validate trusted browser context without requiring prior proof. Tokens SHALL NOT be stored in browser web storage.

#### Scenario: Cross-origin mutation
- **WHEN** an account mutation lacks the expected origin or valid CSRF proof
- **THEN** it is rejected before changing account or business state

### Requirement: Local transport boundary
The local HTTP exception SHALL permit only explicitly configured localhost or loopback origins and loopback published ports; it SHALL NOT activate in development, staging or production profiles. Outside the exception, browser account traffic SHALL require HTTPS. Email links SHALL use the configured public origin rather than request Host headers.

#### Scenario: Unsafe deployment configuration
- **WHEN** a hosted profile requests insecure cookies or the local exception contains a non-loopback origin
- **THEN** startup rejects the configuration instead of silently weakening transport

### Requirement: Enumeration and abuse resistance
Registration, verification requests and recovery requests SHALL return generic account-existence-neutral responses. Login SHALL give generic invalid-credential responses. Send requests SHALL enforce a 60-second cooldown and five-per-hour normalized-email and source-IP limits; login SHALL limit each normalized-email and source-IP bucket to ten failures per 15 minutes. Logs and audit SHALL exclude passwords, tokens and cookie values.

#### Scenario: Repeated attempts
- **WHEN** an email or IP bucket exceeds its limit across processes or restarts
- **THEN** further attempts are refused until the window ends without revealing whether the account exists

### Requirement: Registration HTTP contract
The application SHALL expose POST /api/v1/auth/register accepting name, organization_name, email and password. Valid new and duplicate submissions SHALL return HTTP 202 with the same body {"status":"registration_received"}, without account identifiers, owner sessions or verification secrets. Invalid inputs SHALL use the shared non-sensitive error envelope.

#### Scenario: Accepted pending account
- **WHEN** a valid new registration is submitted with valid browser protection
- **THEN** the response is 202 with the neutral body, the user remains unverified, and no owner session or email is issued by this story

#### Scenario: Repeat and concurrent registration
- **WHEN** valid submissions use the same normalized email, sequentially or concurrently
- **THEN** they receive the same acceptance status and body and leave exactly one user, one password credential, one initial organization and one owner membership
- **AND** existing credentials, display fields and memberships remain unchanged

#### Scenario: Safe validation and dependency errors
- **WHEN** input is malformed, the password is rejected, or persistence is unavailable
- **THEN** the API returns respectively 422 validation_error or 503 dependency_unavailable with correlation and safe field codes, without submitted values, SQL details or secrets

### Requirement: Restricted atomic registration persistence
Registration SHALL create all four account records in one transaction through a restricted auth capability. Failure SHALL leave no partial account records. Unverified membership SHALL confer no workspace authority. Runtime registration SHALL NOT require table ownership, administrative credentials, unrestricted account writes or row-security bypass.

#### Scenario: Organization or membership insertion fails
- **WHEN** a failure occurs after user or credential insertion
- **THEN** all new account records roll back and the transaction releases its connection context

#### Scenario: Runtime capability isolation
- **WHEN** a real restricted auth login registers an account and attempts direct account-table writes, DDL, helper-role assumption or evaluation/workflow reads
- **THEN** registration succeeds through its granted operation and the other operations are denied

### Requirement: Registration input and password provisioning
Registration SHALL require nonblank name and organization_name of at most 4096 characters and a valid email of at most 320 characters. It SHALL apply the existing email and password policy, store only an adaptive password hash, and use a versioned offline common/compromised-password blocklist. Missing or invalid blocklist data SHALL fail registration closed.

#### Scenario: Normalization preserves identity rules
- **WHEN** email includes case variants, surrounding whitespace, dots or plus tags
- **THEN** only surrounding whitespace and complete-address lowercasing affect the identity key, display case is preserved, and dots and plus tags are not rewritten

#### Scenario: Password boundaries and spaces
- **WHEN** passwords contain 14, 15, 128 or 129 Unicode characters, including leading or trailing spaces
- **THEN** only lengths 15 through 128 can pass, the full password is preserved for hashing and verification, and blocked values fail independently of account existence

#### Scenario: Stored credentials and disclosure
- **WHEN** a registration succeeds or fails validation
- **THEN** stored credentials use individually salted adaptive hashes and passwords never appear in response bodies, normal logs, correlation logs or audit

### Requirement: Pre-login browser protection
GET /api/v1/auth/csrf SHALL create a short-lived pre-login context and return a synchronizer proof with Cache-Control: no-store. Registration SHALL require its bound cookie, X-CSRF-Token proof and exact trusted Origin before account mutation. Proofs SHALL expire after 15 minutes, confer no owner authority and remain usable across processes or restarts until expiry.

#### Scenario: Valid bootstrap and registration
- **WHEN** a browser obtains a context and submits registration within its lifetime using the matching proof and trusted origin
- **THEN** browser protection permits registration under the configured HTTPS or explicit local/test loopback policy

#### Scenario: Missing, mismatched or expired proof
- **WHEN** cookie or proof is absent, altered, mismatched or expired, or Origin is absent or untrusted
- **THEN** registration returns 403 forbidden without account mutation or disclosure of submitted secrets

#### Scenario: Unsafe transport configuration
- **WHEN** insecure account transport is enabled outside local/test or an HTTP allowlist includes non-loopback origins
- **THEN** application startup rejects that configuration

### Requirement: Registration diagnostic compatibility
Account persistence SHALL be optional for diagnostic startup. Health and demo behavior SHALL remain available without a database; account routes SHALL fail safely when their required persistence is unconfigured or unavailable. Startup SHALL NOT run migrations.

#### Scenario: Diagnostic-only startup
- **WHEN** the API starts with no account database settings
- **THEN** existing health/demo contracts remain unchanged and registration and CSRF bootstrap return a non-sensitive 503 dependency_unavailable

### Requirement: Verification request HTTP contract
POST /api/v1/auth/verification/request SHALL accept an email and return 202 with {"status":"verification_requested"} for eligible, unknown, verified, disabled and suppressed accounts. It SHALL normalize identity using registration rules and disclose no identifiers or secrets. Registration SHALL remain a separate pending-account operation; callers request verification after registration.

#### Scenario: Neutral issuance and resend
- **WHEN** a valid protected request names a pending account or an unknown, verified or disabled identity
- **THEN** the status/body are identical, and only an eligible pending account receives mail at its stored address
- **AND** normalized email variations identify the same account without modifying stored identity or memberships

#### Scenario: Input and dependency errors
- **WHEN** input is malformed or required database or mail configuration is unavailable
- **THEN** the API returns the shared safe 422 validation_error or 503 dependency_unavailable envelope without submitted values or secrets

### Requirement: Atomic verification token lifecycle
Verification tokens SHALL contain 32 cryptographically random bytes, be stored only as SHA-256 digests, be purpose-bound to verify_email and expire after 24 hours using database time. Issuance SHALL atomically invalidate earlier verification tokens for that user. POST /api/v1/auth/verification/confirm SHALL accept a token and atomically consume it and mark an enabled pending user verified, returning 200 with {"status":"email_verified"}.

#### Scenario: Successful confirmation
- **WHEN** a protected confirmation submits a current valid token
- **THEN** consumption and verified_at commit together and no owner session, credential change or new membership is created

#### Scenario: Invalid and replayed tokens
- **WHEN** confirmation submits a malformed, unknown, expired, replaced, consumed or reset_password token, or a token for a disabled/already verified user
- **THEN** it returns 400 invalid_verification_token in the safe shared envelope without verification mutation

#### Scenario: Concurrent confirmation and replacement
- **WHEN** two confirmations race or issuance races with confirmation for one account
- **THEN** per-account serialization permits at most one consumption, rejects tokens replaced before consumption and never issues a valid verification token after the account becomes verified

### Requirement: Durable verification send suppression
Verification requests SHALL enforce a 60-second normalized-email cooldown and at most five admitted requests per rolling hour in each normalized-email and trusted source-IP bucket. Shared persistent enforcement SHALL include unknown and ineligible accounts, survive restarts and serialize concurrent requests. Suppressed requests SHALL return the same 202 response and SHALL NOT send mail or replace tokens.

#### Scenario: Concurrent and restarted send limits
- **WHEN** requests span processes, normalized case variants, account-existence states or a service restart
- **THEN** the shared buckets enforce the same limits, without disclosing account existence

#### Scenario: Forwarded source spoofing
- **WHEN** an untrusted peer supplies forwarding headers
- **THEN** it cannot select the throttle source IP; only explicitly configured trusted proxy hops can supply forwarded identity

### Requirement: Private verification email delivery
The application SHALL send actual server-generated verification messages through private local Mailpit using synthetic identities. Links SHALL use the configured public origin and /verify-email#token=<secret>, never request Host or query-string tokens. Delivery SHALL follow committed token issuance. SMTP failure SHALL leave a recoverable pending account and SHALL NOT disclose account existence through the request response.

#### Scenario: Mailpit capture
- **WHEN** an eligible verification request is admitted
- **THEN** Mailpit captures a message to the stored address containing the current fragment link, its expiry and instructions that verification does not sign the owner in

#### Scenario: SMTP failure or process interruption
- **WHEN** delivery fails after issuance or the process exits before sending
- **THEN** the account remains pending, the request response if produced remains neutral, no secret is logged and a later admitted resend replaces the token and can deliver a new link

### Requirement: Verification browser protection and authority boundary
Verification request and confirmation SHALL require the existing bound pre-login cookie/proof, exact trusted Origin and account transport policy. GET SHALL NOT issue, consume or confirm tokens. Responses SHALL use no-store. Verification secrets SHALL NOT enter logs, audit, workflow inputs or browser storage. Unverified accounts SHALL retain no workspace authority; verification alone SHALL NOT grant a session or client-upload authority.

#### Scenario: Rejected browser mutation
- **WHEN** origin or CSRF proof is absent, mismatched or expired
- **THEN** verification endpoints return 403 forbidden before token or send-limit mutation

#### Scenario: No authority escalation
- **WHEN** an unverified identity attempts an organization operation or verification succeeds
- **THEN** the former is denied by existing storage gates and the latter issues no owner or upload session

### Requirement: Restricted verification persistence and diagnostics
Verification SHALL use narrow restricted auth capabilities without direct runtime account-table writes, administrative credentials or row-security bypass. Account and mail dependencies SHALL remain optional for health/demo startup. Verification endpoints SHALL fail safely when required configuration or persistence is unavailable. Startup SHALL NOT migrate databases.

#### Scenario: Runtime isolation and outage
- **WHEN** verification runs through a real restricted auth login or its database becomes unavailable
- **THEN** granted verification operations work, unrelated table/DDL/workflow/evaluation access remains denied, and outages yield safe 503 errors while health/demo contracts remain unchanged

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

### Requirement: Recovery request HTTP contract
POST /api/v1/auth/recovery/request SHALL accept email and return 202 with status recovery_requested for eligible, unknown, disabled and suppressed identities. Identity normalization SHALL match registration. Only enabled users with password credentials SHALL receive recovery mail; pending verification SHALL remain unchanged. Responses SHALL expose no account identifiers, tokens or owner authority.

#### Scenario: Neutral request and resend
- **WHEN** a protected request names an enabled password account, an unknown/disabled identity or a suppressed recipient
- **THEN** it receives identical status/body, and only an eligible admitted account receives mail at its stored address

#### Scenario: Pending identity
- **WHEN** a pending unverified password account completes recovery
- **THEN** it remains unverified and cannot obtain workspace authority before the separate verification flow

### Requirement: Durable recovery send limits
Recovery requests SHALL enforce a 60-second normalized-email cooldown and at most five admitted requests per rolling hour in each normalized-email and trusted source-IP bucket. Limits SHALL be separate from verification send counters, apply to unknown/ineligible identities, serialize concurrent admission and survive processes/restarts. Suppression SHALL return the same 202 and SHALL NOT replace a token or send mail.

#### Scenario: Parallel requests and restart
- **WHEN** requests race across processes, normalized-email variations or an API/database restart
- **THEN** cooldown/hourly limits persist without disclosing identity existence, and an untrusted forwarding header cannot select the IP bucket

### Requirement: Private recovery token and email lifecycle
Reset tokens SHALL contain 32 random bytes, be stored only as SHA-256 digests with purpose reset_password, expire after 30 minutes using database time and be single-use. An admitted resend SHALL invalidate earlier reset tokens for that user without changing verification tokens. Mailpit delivery SHALL follow committed issuance and use the configured public origin plus /reset-password#token=<secret>.

#### Scenario: Host spoofing and replacement
- **WHEN** an eligible resend is admitted with a malicious request Host
- **THEN** the new mail uses the configured origin, earlier reset links fail, and verification-purpose tokens remain unaffected

#### Scenario: Delivery interruption
- **WHEN** SMTP fails or the process exits after committed issuance
- **THEN** the response if produced remains neutral, the account/password/sessions remain unchanged, no secret is logged and a later admitted resend can replace the undelivered token

### Requirement: Recovery confirmation and password policy
POST /api/v1/auth/recovery/confirm SHALL accept token and password, return 200 with status password_reset on success, and return 400 invalid_reset_token for malformed, unknown, expired, replaced, consumed or wrong-purpose tokens. Passwords SHALL follow the maintained 15–128-character exact-input, adaptive-hash and offline-blocklist policy. Rejected passwords SHALL return safe 422 validation_error without consuming the token or changing credentials.

#### Scenario: Invalid link
- **WHEN** an otherwise valid protected confirmation submits an invalid reset token or one belonging to a disabled user
- **THEN** it returns the same invalid_reset_token error without account changes

#### Scenario: Password boundaries and dependency failure
- **WHEN** a new password has 14/15/128/129 Unicode characters, surrounding spaces, a blocked value or unavailable blocklist/hash capacity
- **THEN** exact input and maintained length/blocklist rules apply independently of account existence; dependency failures return 503 without consuming the token

### Requirement: Atomic reset and session invalidation
Successful reset SHALL atomically consume current reset tokens, replace the password hash, advance the user and password credential versions together, and revoke every owner session for that user. Profile, verification and membership state SHALL remain unchanged. Recovery SHALL NOT issue a session; fresh login SHALL be required. Issuance, consumption and login races SHALL NOT permit replay or an outdated credential result to grant authority.

#### Scenario: Parallel confirmation and rollback
- **WHEN** two confirmations race on one token or a write fails during reset
- **THEN** at most one reset commits, and any failed transaction preserves the token, old hash/versions and prior session state together

#### Scenario: All devices and login in flight
- **WHEN** reset commits while multiple owner sessions exist and a login is verifying the old password
- **THEN** old cookies and proofs cannot authorize later requests; a login issued before reset is revoked, and one finalized afterward fails its credential-version check

### Requirement: Durable recovery confirmation limits
Confirmation SHALL atomically admit at most ten failed or unresolved attempts per rolling 15 minutes in each submitted-token-digest and trusted source-IP bucket before adaptive hashing. Unknown tokens SHALL receive the same enforcement. Success SHALL release only its reservation; abandoned attempts SHALL stay counted until window expiry and SHALL NOT later finalize a reset. Throttling SHALL return 429 rate_limited with Retry-After of 1–900 seconds.

#### Scenario: Concurrent guesses and crashed verifier
- **WHEN** more than ten requests race on a token or IP, including unknown tokens and interrupted processes
- **THEN** only ten attempts are admitted, limits survive restart, and expired reservations cannot reset a password

### Requirement: Recovery browser and authority boundaries
Recovery POSTs SHALL require exact trusted Origin, configured account transport and a matching pre-login or current owner-session CSRF proof. Proofs SHALL confer no reset authority without the reset token. GET/navigation SHALL NOT request mail or consume tokens. Successful reset SHALL clear the initiating browser's owner cookie if present without granting login. Responses SHALL use no-store and shared safe correlated errors.

#### Scenario: Signed-in and signed-out recovery
- **WHEN** a browser submits valid reset input with its matching pre-login or owner-session proof
- **THEN** either browser context is supported, and successful reset requires fresh login even on the initiating device

#### Scenario: Unsafe input
- **WHEN** Origin/proof/transport fails or the protected body is malformed/oversized
- **THEN** the API returns respectively 403 forbidden or 422 validation_error without token, credential or throttle mutation

### Requirement: Restricted recovery persistence and diagnostics
Recovery SHALL use narrow auth capabilities without runtime account-table writes, administrative credentials, ownership or row-security bypass. Passwords, hashes, tokens and cookies SHALL remain absent from logs, audit, workflow inputs and ordinary responses. Missing persistence/mail configuration SHALL fail safely with 503 while health/demo startup stays database-independent and never migrates. Cleanup SHALL be explicit and bounded.

#### Scenario: Isolation and cleanup
- **WHEN** recovery runs through real restricted database roles or cleanup executes
- **THEN** only granted recovery operations work, workflow/evaluation and unrelated account access remain denied, and cleanup removes only expired/consumed recovery records within its batch limits

### Requirement: Referer-free proof bootstrap
POST /api/v1/auth/csrf SHALL accept an empty request and require one exact trusted Origin and valid account transport without Referer fallback or prior proof. It SHALL return the existing csrf_token shape with no-store, rotate proof for a valid owner cookie without extending expiry, or issue the existing 15-minute pre-login context. It SHALL confer no account authority, send no mail and leave GET bootstrap behavior unchanged.

#### Scenario: No-referrer browser
- **WHEN** a same-origin verification/reset page sends an empty POST with browser Origin, cookie credentials and no Referer
- **THEN** it receives a matching current-context proof that can authorize the later explicit token confirmation, while the token remains separate and secret

#### Scenario: Reject untrusted bootstrap before changes
- **WHEN** POST bootstrap has absent, null, multiple or untrusted Origin, unsupported transport, or uses only a trusted Referer
- **THEN** it returns safe 403 forbidden without issuing/replacing cookies or rotating/storing proof; an untrusted caller cannot use Referer, forwarded headers or missing Origin as fallback

#### Scenario: Nonempty bootstrap request
- **WHEN** a trusted caller sends a nonempty POST bootstrap body
- **THEN** it receives safe 422 validation_error before issuance, without account/proof/cookie mutation

#### Scenario: Existing cookie and lifetime behavior
- **WHEN** a valid owner cookie bootstraps, or an invalid/expired owner cookie falls back to pre-login context
- **THEN** the existing proof/cookie selection and ambiguity rules apply, a live owner never falls back to an independently supplied pre-login proof, no owner session is created or renewed, and proof rotation follows the same latest-proof rules as GET

#### Scenario: Existing GET and account mutations
- **WHEN** an existing caller uses trusted GET bootstrap or submits registration, login, verification, reset or logout
- **THEN** GET retains its trusted Origin/Referer behavior, and every account mutation still requires its existing exact Origin, matching context proof and any required credentials/token

#### Scenario: Service failure and compatible publication
- **WHEN** required persistence is unavailable or the new operation is exported to HTTP consumers
- **THEN** bootstrap uses safe correlated errors without changing health/demo behavior, and an additive immutable contract candidate preserves all previous releases and existing operation shapes
