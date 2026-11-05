# Spec Delta

## ADDED Requirements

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
