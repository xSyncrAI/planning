# xSyncrAI — Accounts and Secure Intake

This is the maintained design for owner access and restricted external submissions. Owner authentication and client upload verification are separate security boundaries. Neither is implemented by the current service scaffolds.

## Owner accounts

Status: proposed MVP 1 onboarding design. Confirm the approach in **xSyncrAI-009** before implementation. This is separate from client upload-code verification.

### Proposed owner experience

1. Register using a name, email, password, and organization name.
2. Verify the owner email through a single-use message captured by local Mailpit.
3. Log in to a server-managed session and access the organization's workspace.
4. Create client upload requests, review submissions, and manage reconciliation within that organization.
5. Log out or recover a forgotten password through an expiring one-use recovery link in Mailpit.

MVP 1 assumes one initial owner per organization and no team invitation/admin UI. The [005 data model](xSyncrAI-PostgreSQL-Data-Model.md) supports one global user identity per email and independent organization memberships, so future additional users or workspaces do not require duplicate accounts. Credentials, recovery and owner sessions belong to the global user; roles and revocation belong to memberships. Organization-owned business records carry organization identity; global account records are a deliberate exception. A client is a request-scoped uploader, not a registered owner. Client codes must never become owner login credentials.

Application users do not each receive a PostgreSQL login. Restricted service roles connect to PostgreSQL. Composite organization foreign keys, application authorization and forced row-level security form the proposed database boundary. Backend code sets transaction-local access context after verifying the owner or upload session; separate narrow capabilities cover pre-login lookups and workers. This is reference DDL design, not implemented endpoint security. Email normalization in 005 is a proposed convention for 009 to review; onboarding flow, authentication libraries, lifetimes and local transport remain 009 decisions.

### Backend and data requirements

Extend the application schema with users, organizations, memberships, owner sessions, email-verification tokens, and password-reset tokens. Use maintained password hashing and verification libraries, protected secret verifiers, transactional user/organization creation, session revocation, throttling, and audit events without passwords/tokens. Keep owner sessions separate from client-upload sessions and enforce organization scope on every protected endpoint. Invalid account/recovery attempts use generic responses where needed to avoid enumeration.

Proposed endpoint families are registration, email-verification request/confirmation, login, logout, current-account context, and password-recovery request/confirmation. The application API owns these functions; neither the browser nor the LangGraph service controls authorization.

### Local-first setup

Run the real authentication and code-validation logic locally. Deliver verification/recovery/client-code emails to Mailpit on the private Compose network, with its inbox exposed only on loopback for developers. Use a local same-origin gateway and locally trusted HTTPS for secure-cookie flows, or document a loopback-only development transport exception that cannot activate in a hosted profile. Test CSRF/origin handling and session expiration; local deployment does not justify omitting access checks.

Test accounts use synthetic names and `.test` addresses. The generator may create reproducible business fixtures, but production-style secrets and user verification codes must use secure runtime generation. Tests control time through dependency injection, never a runtime endpoint that returns codes or bypasses verification. Mailpit access itself is a local developer capability, not a client feature.

### Decisions still required

- Confirm self-registration versus pre-created owner accounts or an external identity provider.
- Select maintained authentication/password/session libraries and password/session lifetimes.
- Confirm local HTTPS/gateway tooling and account-verification/reset token lifetimes.
- Keep any external email-provider/domain setup outside the required local acceptance run.

### Acceptance

Stories **xSyncrAI-009–015** and **xSyncrAI-052** cover design, implementation, and UI. Validate registration rollback, duplicate emails, email verification, invalid credentials, logout/recovery revocation, throttling, CSRF, and attempts to read or mutate another organization's records. Seed two synthetic organizations to verify boundaries, even if each demonstration account uses only one.

See the [delivery backlog](../delivery/xSyncrAI-MVP1-Backlog.md), [Phase 1 plan](../delivery/xSyncrAI-MVP1-Backlog.md#phase-1--foundations-and-secure-intake), and [client-intake specification](xSyncrAI-Accounts-and-Intake.md#secure-client-intake).

## Secure client intake

Status: user-approved core deliverable for [MVP 1 Phase 1](../delivery/xSyncrAI-MVP1-Backlog.md#phase-1--foundations-and-secure-intake). Security parameters below are proposed defaults, not implemented guarantees. This extends the single-reviewer workflow with an external uploader; it does not introduce a full client portal.

### User experience

1. An authenticated account owner creates an upload request for a named client and a specific verified destination email. The request belongs to the owner's organization and a designated intake batch.
2. The owner shares the invitation link. The link expires after 24 hours unless revoked earlier.
3. The client opens the link and requests a verification code. The server sends the code only to the email already bound to that request, never an address supplied by the visitor.
4. The client enters the code within 10 minutes. Successful verification consumes the code and establishes an upload-only session valid for 30 minutes or until invitation expiry, whichever comes first.
5. The client selects supporting files and submits once. Submission closes the invitation and its upload sessions. The client sees a receipt with a submission ID and file count, not other account information.
6. The owner sees the client-labeled submission, file validation status, and audit history in the intake inbox. Only validated files enter the normal reconciliation intake, which the owner starts explicitly.

The invitation link and the verification code have separate expirations. Resending a code invalidates the older code but does not extend the invitation. Expired or revoked invitations require the owner to issue a new request. The client cannot change the bound email; the owner must revoke and replace an incorrect request.

### Proposed limits

| Control | Default |
| --- | --- |
| Invitation validity | 24 hours, owner-revocable |
| Verification code | Cryptographically random 8-digit numeric code; 10 minutes; one successful use |
| Failed verification attempts | 5 per invitation across resends, then owner must revoke/reissue |
| Resend throttling | At least 60 seconds between sends and at most 5 per hour per invitation, plus recipient/IP limits |
| Verified upload session | 30-minute absolute expiry, bounded by invitation expiry |
| Submission | One completed submission per invitation; retries use an idempotency key |
| File limits | Up to 10 files, 10 MB per file, 50 MB total per request; enforce at proxy and server |
| Formats | Declared supported PDF, CSV, TXT, and EML only; no archives or executables |

These defaults can be tuned after testing. Email-code verification establishes access to the designated mailbox. Do not describe a link and code delivered through that mailbox as independent multi-factor authentication or proof of the client's legal identity.

### Security implementation requirements

- All enforcement runs in the application API using server time. Browser timers and disabled buttons are convenience only.
- Generate high-entropy invitation and session secrets using a cryptographically secure generator. Store only digests of those secrets. Store short-code verifiers using a keyed HMAC with a server-held secret, bound to invitation ID and code generation, to resist offline guessing if the database is exposed. Never store or log plaintext codes, invitation tokens, or session secrets.
- Atomically check expiry/revocation/attempt limits and consume codes. Concurrent verification must not reuse a code. Increment failed-attempt counters atomically; resend does not reset them.
- Keep invitation secrets out of analytics and referrers. Prefer a URL fragment exchanged by the client page for an opaque challenge, then remove the fragment from history. Apply TLS, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, and no third-party scripts on client intake pages.
- Use a scoped HttpOnly, Secure, SameSite cookie for upload sessions, separate from owner sessions. Add CSRF/origin checks and exact-origin CORS rules for credentialed mutations. Recheck invitation revocation, expiry, organization scope, and completion on every upload/finalization call.
- An upload-only session permits adding files to that request and viewing its own receipt only. It cannot list or download account documents, inspect reconciliation cases, choose another organization, approve exceptions, create invites, or modify policy.
- Owner login and organization authorization are required before creating, viewing, or revoking upload requests. A mock reviewer identity is insufficient for hosted external intake.
- Validate extension, detected content, safe parsing, size, count, and aggregate quotas. Use generated storage keys, quarantine uploads outside publicly served paths, scan before preview/parsing, and reject or hold files that fail validation. Do not render untrusted HTML/email bodies as active content.
- Finalize submission, its intake record, audit event, and consumed-invitation state in one database transaction. Stage file writes separately and clean up abandoned files. Repeated finalization returns the same receipt, not a second submission.
- Revocation closes all outstanding sessions. Submission uses a request-row lock or equivalent concurrency control so another open tab cannot submit again. Uploads in flight after expiry/revocation cannot become usable evidence.
- Log invitation creation, code-send events, failed/successful verification, revocation, upload outcomes, and submission using internal identifiers without secrets. Do not expose client email or owner details before verification; use generic errors and a masked recipient hint where appropriate.
- Deliver codes through a server-side transactional email adapter. Local development uses a private Mailpit inbox to capture real server-generated codes; tests may inject time without bypassing verification. No SMTP server implementation is needed; that is not a publicly usable secure email flow. Do not send real messages from this planning task.

The design adapts expiring, single-use token and throttling principles from [OWASP's token guidance](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), plus [OWASP's file-upload controls](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html). The concrete lifetimes and limits above are project proposals.

### Architecture additions

The existing React/Material UI frontend gets owner upload-request and client intake screens. FastAPI application API owns invitations, verification, email delivery, sessions, and submissions. The LangGraph service receives only validated evidence through the existing intake boundary; it never handles invitation codes or client authentication.

Add application-owned PostgreSQL tables for `clients`, `upload_requests`, `upload_challenges`, `upload_sessions`, `client_submissions`, and `submission_files`, with organization/request foreign keys, token digests or code verifiers, expirations, attempts, status, and audit references. Model secret digests and session expiry as first-class columns. Do not expose these tables to the workflow role. Owner and client actions carry distinct actor identities in audit events. Session records remain server-revocable.

| Endpoint family | Access and purpose |
| --- | --- |
| `POST /api/v1/upload-requests` | Authenticated owner creates a client-bound request |
| `GET /api/v1/upload-requests` | Owner lists requests/submissions within their organization |
| `POST /api/v1/upload-requests/{id}/revoke` | Owner revokes request and all sessions |
| `POST /client/v1/invitations/exchange` | Exchange invitation secret for a restricted verification challenge |
| `POST /client/v1/challenges/{id}/code` | Send/resend to the bound email, subject to limits |
| `POST /client/v1/challenges/{id}/verify` | Validate and consume code; create upload-only session |
| `POST /client/v1/submission/files` | Stage authorized files for this session's request only |
| `POST /client/v1/submission/finalize` | Atomically finalize once and return a scoped receipt |

### Acceptance and scope

Test wrong/expired/reused codes, attempts across resends, send throttling, simultaneous verification, expired/revoked sessions, cross-client and cross-organization access, oversized/spoofed files, quarantine failures, duplicate finalization, and owner-only reconciliation initiation. Confirm the uploader cannot access cases or other files and that secrets do not appear in logs/referrers.

This is a new core feature, #21, retaining the existing feature IDs. Core scope is now 1–16 plus 21. Features 17–19 remain stretch and 20 remains MVP 3. Revisit effort and timeline because external intake requires more than a public upload form. Synthetic-only data remains mandatory for the POC.

The HTML mock demonstrates only the interaction. A displayed demo code and browser-only expiry are intentionally inspectable and provide no real security. No email sends, server authentication, file scanning, or file uploads occur there.
