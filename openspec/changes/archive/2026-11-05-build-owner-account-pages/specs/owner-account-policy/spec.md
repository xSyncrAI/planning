# Spec Delta

## MODIFIED Requirements

### Requirement: Browser transport and CSRF
Owner session secrets SHALL travel only in host-only HttpOnly SameSite=Lax cookies with Path=/ and no Domain. Secure SHALL be required except in an explicit local/test loopback HTTP profile. Account mutations SHALL require exact trusted Origin and bound CSRF proof. Proof bootstrap SHALL validate trusted browser context without requiring prior proof. Tokens SHALL NOT be stored in browser web storage.

#### Scenario: Cross-origin mutation
- **WHEN** an account mutation lacks the expected origin or valid CSRF proof
- **THEN** it is rejected before changing account or business state

## ADDED Requirements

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
