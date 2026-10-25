# xSyncrAI — Account Creation and Local Access

Status: proposed MVP 1 onboarding design. Confirm the approach in **xSyncrAI-009** before implementation. This is separate from client upload-code verification.

## Proposed owner experience

1. Register using a name, email, password, and organization name.
2. Verify the owner email through a single-use message captured by local Mailpit.
3. Log in to a server-managed session and access the organization's workspace.
4. Create client upload requests, review submissions, and manage reconciliation within that organization.
5. Log out or recover a forgotten password through an expiring one-use recovery link in Mailpit.

MVP 1 assumes one initial owner per organization and no team invitation/admin UI. Every record carries organization ownership. A client is a request-scoped uploader, not a registered owner. Client codes must never become owner login credentials.

## Backend and data requirements

Extend the application schema with users, organizations, memberships, owner sessions, email-verification tokens, and password-reset tokens. Use maintained password hashing and verification libraries, protected secret verifiers, transactional user/organization creation, session revocation, throttling, and audit events without passwords/tokens. Keep owner sessions separate from client-upload sessions and enforce organization scope on every protected endpoint. Invalid account/recovery attempts use generic responses where needed to avoid enumeration.

Proposed endpoint families are registration, email-verification request/confirmation, login, logout, current-account context, and password-recovery request/confirmation. The application API owns these functions; neither the browser nor the LangGraph service controls authorization.

## Local-first setup

Run the real authentication and code-validation logic locally. Deliver verification/recovery/client-code emails to Mailpit on the private Compose network, with its inbox exposed only on loopback for developers. Use a local same-origin gateway and locally trusted HTTPS for secure-cookie flows, or document a loopback-only development transport exception that cannot activate in a hosted profile. Test CSRF/origin handling and session expiration; local deployment does not justify omitting access checks.

Test accounts use synthetic names and `.test` addresses. The generator may create reproducible business fixtures, but production-style secrets and user verification codes must use secure runtime generation. Tests control time through dependency injection, never a runtime endpoint that returns codes or bypasses verification. Mailpit access itself is a local developer capability, not a client feature.

## Decisions still required

- Confirm self-registration versus pre-created owner accounts or an external identity provider.
- Select maintained authentication/password/session libraries and password/session lifetimes.
- Confirm local HTTPS/gateway tooling and account-verification/reset token lifetimes.
- Keep any external email-provider/domain setup outside the required local acceptance run.

## Acceptance

Stories **xSyncrAI-009–015** and **xSyncrAI-052** cover design, implementation, and UI. Validate registration rollback, duplicate emails, email verification, invalid credentials, logout/recovery revocation, throttling, CSRF, and attempts to read or mutate another organization's records. Seed two synthetic organizations to verify boundaries, even if each demonstration account uses only one.

See the [delivery backlog](../delivery/xSyncrAI-MVP1-Backlog.md), [Phase 1 plan](../delivery/SyncrAI-MVP1-Phase1.md), and [client-intake specification](SyncrAI-Client-Intake.md).
