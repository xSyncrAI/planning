# Spec Delta

## MODIFIED Requirements

### Requirement: Safe session checking and account handoff
Private routes SHALL validate the cookie-backed current account before rendering. Initial 401 SHALL lead to `/login`; a later 401 SHALL clear private state with session-ended feedback. Network, timeout, malformed-response and 5xx failures SHALL remain retryable service errors rather than successful authentication or sign-out. Only allowlisted internal destinations SHALL survive an account handoff.

#### Scenario: Slow startup and retry
- **WHEN** current-account validation is pending or fails with an unavailable dependency
- **THEN** an accessible loading or retry state appears without cached identity, owner navigation or a fabricated successful session

#### Scenario: Account pages not delivered yet
- **WHEN** a signed-out user reaches `/login` before 052
- **THEN** the page honestly identifies the pending sign-in UI and links to public diagnostics, without a sample-login bypass or credential form

#### Scenario: Return target cannot escape the application
- **WHEN** a handoff is given an external, unknown or token-bearing return target
- **THEN** it falls back to Overview and never redirects to that target or persists secrets

#### Scenario: Account pages available
- **WHEN** a signed-out user reaches `/login` after account-page delivery
- **THEN** a real sign-in form replaces the temporary handoff, and successful credential submission still requires current-account validation before safe internal navigation; existing no-access, organization-selection and expiry behavior remains authoritative
