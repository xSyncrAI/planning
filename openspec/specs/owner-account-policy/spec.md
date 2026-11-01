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
Owner session secrets SHALL travel only in host-only HttpOnly SameSite=Lax cookies with Path=/ and no Domain. Secure SHALL be required except in an explicit local/test loopback HTTP profile. Unsafe browser requests, including login and registration, SHALL require exact trusted Origin validation and CSRF protection. Tokens SHALL NOT be stored in browser web storage.

#### Scenario: Cross-origin mutation
- **WHEN** an unsafe request lacks the expected origin or valid CSRF proof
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
