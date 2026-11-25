# owner-account-onboarding Specification

## Purpose

Provide an accessible browser journey from owner registration through verified sign-in and safe recovery, using real local account services rather than prototype authority.

## Requirements

### Requirement: Account routes and presentation
The application SHALL provide public sign-in, registration, verification request/confirmation and recovery request/reset pages matching the scoped account mock. Desktop and 390px layouts SHALL support keyboard operation, meaningful focus, labelled inputs, autofill, password visibility and accessible validation/loading/results. Runtime SHALL NOT expose sample credentials, simulated mail links, scenario controls or fabricated workspace authority.

#### Scenario: Inspect account pages
- **WHEN** a user opens `/login`, `/register`, `/verify-email/request`, `/verify-email`, `/forgot-password` or `/reset-password`
- **THEN** the relevant real account flow uses the mock's navy evidence panel, light blue-slate form canvas, white content surfaces and indigo actions/focus; the illustration reduces to a compact brand header on narrow screens without horizontal overflow

#### Scenario: Keyboard and password interactions
- **WHEN** the user navigates by keyboard, submits with Enter, pastes a password or toggles its visibility
- **THEN** focus stays predictable, errors are associated with fields and announced, password visibility exposes its state, and login provides Caps Lock feedback without logging input

### Requirement: Exact password and form validation
Account forms SHALL enforce the maintained 15–128 Unicode-character password policy without trimming or normalization, allow spaces/paste and leave compromised-password enforcement to the server. Registration SHALL collect name, organization name, email and password; reset SHALL require matching new-password confirmation. Client errors SHALL prevent invalid submissions without replacing server validation.

#### Scenario: Boundaries and server policy rejection
- **WHEN** passwords contain 14, 15, 128 or 129 Unicode characters, astral characters or surrounding spaces, or the server rejects a compromised password
- **THEN** code-point length and exact input are preserved, five characters fail despite the mock minimum, and safe corrective feedback appears without echoing passwords

#### Scenario: Invalid account fields
- **WHEN** name/organization is blank or exceeds 4096 characters, email is invalid or exceeds the API limit, or reset confirmation differs
- **THEN** submission is blocked, the first invalid field receives focus and field-associated guidance explains the correction

### Requirement: Registration and verification mail requests
Registration SHALL use the real pending-account API and neutral acceptance copy, then offer a separate explicit initial verification-send action. Verification requests/resends SHALL accept an editable email, use generic account-existence-neutral results and show a 60-second cooldown after accepted requests. Acceptance SHALL NOT claim that mail was delivered, a new identity was created or verification succeeded.

#### Scenario: New or duplicate registration
- **WHEN** registration returns `registration_received` for a new or existing email
- **THEN** the same pending-verification guidance and explicit send action appear, without automatic login or an invented organization

#### Scenario: Initial send and resend
- **WHEN** the user requests verification or resends after the cooldown
- **THEN** a real protected request is made and neutral inbox guidance explains 24-hour links and replacement; suppressed or failed SMTP delivery is not represented as confirmed delivery

### Requirement: Private token landing lifecycle
Verification and reset pages SHALL promptly remove fragment tokens from the current history entry and retain them only in memory. They SHALL use no-referrer and no-store, load no third-party resources and never send tokens on page load. GET, navigation, refresh and prefetch SHALL NOT verify, send mail or change a password. Missing/malformed tokens SHALL show a safe link-recovery path without persisting or reflecting secrets.

#### Scenario: Open and refresh an emailed link
- **WHEN** a real `/verify-email#token=...` or `/reset-password#token=...` link opens
- **THEN** the fragment is scrubbed before account rendering, no confirmation runs automatically, and a subsequent reload without a new link reports a missing token rather than recovering it from storage or history

#### Scenario: Remount, replacement and navigation away
- **WHEN** rendering remounts, another fragment link arrives, an older request resolves, or the user leaves the token flow
- **THEN** remount does not lose a valid current in-memory token, replacement invalidates older work, and leaving clears retained secrets; tokens never enter router state, logs, URLs after scrubbing or state-inspection history

### Requirement: Explicit email confirmation
Email confirmation SHALL require a user action, a current verification token and valid pre-login browser proof. Successful confirmation SHALL show email-verified feedback and offer fresh sign-in without creating a session. Invalid, expired, replaced, replayed and wrong-purpose links SHALL share safe recovery guidance; dependency or CSRF failures SHALL remain distinguishable retryable states.

#### Scenario: Valid or unusable verification link
- **WHEN** an explicit protected confirmation succeeds or returns `invalid_verification_token`
- **THEN** success offers sign-in and clears the token, while unusable-link feedback offers a new verification request without revealing or inventing account state

#### Scenario: Existing owner session
- **WHEN** a verification request or confirmation would use a live owner context where the API requires pre-login proof
- **THEN** the page offers explicit shared sign-out before obtaining pre-login proof and confirming; it neither silently logs out nor weakens proof binding, and preserves a pending link only in memory during that action

### Requirement: Credential sign-in and session handoff
Sign-in SHALL use the real login API and authoritative current-account validation before private content appears. It SHALL distinguish generic invalid credentials, correct-credential verification-required feedback, throttling, expired proof and unavailable service. Success SHALL clear password input and continue only to a safe allowlisted destination or the shared no-access/organization-selection state.

#### Scenario: Success and failure
- **WHEN** login succeeds, fails credentials, requires verification or cannot confirm current account context
- **THEN** only a validated current session reaches private content; generic credential failures clear the password, verification-required feedback offers a send flow, and uncertain state remains guarded and retryable

#### Scenario: Already signed in or signed out
- **WHEN** a valid owner opens account creation/sign-in pages or chooses sign-out
- **THEN** real current context offers workspace continuation or explicit shared sign-out for switching accounts; no duplicate auth authority or unsupported additional-organization creation is invented

### Requirement: Recovery and fresh login
Recovery request SHALL use neutral inbox guidance and real local email delivery. Reset SHALL require explicit submission of a current reset token and a policy-valid confirmed password. Successful reset SHALL clear retained secrets, invalidate local session/workspace context and notify other tabs to revalidate, then offer fresh sign-in. It SHALL NOT automatically authenticate or change verification/membership state.

#### Scenario: Request and complete recovery
- **WHEN** an eligible or unknown email requests recovery and the user follows a real reset link
- **THEN** request feedback is indistinguishable, describes 30-minute single-use links, and only successful protected reset shows completion and requires a new login

#### Scenario: Rejected password or link
- **WHEN** reset returns password validation failure, `invalid_reset_token`, dependency failure or confirmation throttling
- **THEN** safe feedback supports correction or a new link as appropriate; a policy rejection does not falsely consume the link and success is never fabricated

### Requirement: Bounded operations and secret-safe feedback
Account operations SHALL be bounded, prevent duplicate submission and reject stale responses. Proofs and passwords SHALL remain outside persisted/shared inspection state. A CSRF failure SHALL require explicit fresh-proof retry without replaying a mutation automatically. Valid Retry-After SHALL drive accessible throttling feedback; client cooldowns SHALL NOT replace durable server limits or reset them.

#### Scenario: Expired proof, timeout and navigation
- **WHEN** an operation receives 403 forbidden, times out, is superseded or finishes after navigation away
- **THEN** no stale success or automatic unsafe retry occurs; active errors offer safe explicit recovery with correlation metadata only

#### Scenario: Rate limit and neutral suppression
- **WHEN** login/reset confirmation returns 429 or a mail request returns neutral 202 despite suppression
- **THEN** bounded Retry-After or a conservative retry message is shown for 429, and send cooldowns remain advisory with no account-existence or delivery claim
