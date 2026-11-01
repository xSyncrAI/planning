# Spec Delta

## ADDED Requirements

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
