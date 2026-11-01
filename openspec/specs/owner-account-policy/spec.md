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
