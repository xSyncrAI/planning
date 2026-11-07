# xSyncrAI — Accounts and Secure Intake

This is the maintained design for owner access and restricted external submissions. Owner authentication and client upload verification are separate security boundaries. Owner registration and pre-login CSRF are implemented in 010; owner login/logout and session APIs are implemented in 012; client upload verification remains downstream.

## Owner accounts

Status: owner policy adopted through [xSyncrAI-009](../../tasks/xSyncrAI-009.md) on November 1, 2026 after the user requested apply of the plan. The user authorized archival after confirming its documentation-only scope; the policy spike is complete. Registration now persists pending accounts through [xSyncrAI-010](../../tasks/xSyncrAI-010.md); verification API/email is implemented in [011](../../tasks/xSyncrAI-011.md); login sessions are implemented in [012](../../tasks/xSyncrAI-012.md); recovery API/email is implemented in [014](../../tasks/xSyncrAI-014.md). This is separate from client upload-code verification.

### Owner experience and identity

1. Self-register using a name, email, password, and organization name. Create the global user, credential, organization and initial owner membership in one transaction; any partial failure rolls back all four.
2. Verify the owner email through a single-use link captured by local Mailpit. Unverified users have no workspace authority.
3. Log in to a server-managed owner session and access only organizations with active membership.
4. Create client upload requests, review submissions, and manage reconciliation within that organization.
5. Log out or recover a forgotten password through an expiring one-use recovery link in Mailpit. Verification and reset do not automatically log the owner in.

MVP 1 uses one initial owner per organization, without a team invitation/admin UI or external identity provider. Seeded accounts are test fixtures, not the required onboarding route. The [005 data model](xSyncrAI-PostgreSQL-Data-Model.md) supports one global identity per email and independent organization memberships. Preserve the display email; derive the unique identity key by trimming surrounding whitespace and lowercasing the complete address. Do not strip dots or plus tags. This deliberately merges case variants even in the local part. Duplicate registration neither creates another organization nor adds a membership to an existing account.

Credentials, recovery and sessions belong to the global user; roles and revocation belong to memberships. Recovery preserves identity and memberships. Organization business records carry organization identity. A client is a request-scoped uploader, not a registered owner, and client codes never become owner credentials.

Application users do not each receive a PostgreSQL login. Restricted service roles, composite organization foreign keys and forced row-level security support the database boundary. The backend must authenticate and check active membership before selecting transaction-local user/organization context. A cookie or submitted organization identifier alone never authorizes access. Workflow cannot grant authority or read account secrets.

### Password, verification and session policy

| Concern | Adopted owner policy |
| --- | --- |
| Password input | 15–128 Unicode characters; allow spaces and paste, preserve the full value without trimming. Reject common/compromised passwords using a versioned offline blocklist. No composition rules or routine expiry. |
| Password hashing | Use `pwdlib[argon2]` with Argon2id. Story 010 pins compatible dependencies, benchmarks hashing settings and records blocklist provenance. No passwords in logs, responses or audit. |
| Secret generation/storage | Python `secrets` generates 32 random bytes per session or account token, encoded URL-safely. Store only SHA-256 digests and use constant-time comparison. Tokens are purpose-bound and single-use where applicable. |
| Email verification | Single-use link expires after 24 hours. Resend invalidates prior verification tokens; reject expired, consumed, replaced and wrong-purpose tokens. |
| Password recovery | Single-use link expires after 30 minutes. Resend invalidates prior reset tokens. Consume reset token, advance credential version and revoke every owner session atomically under locks. Require a fresh login afterward. |
| Session lifetime | Fresh opaque token at successful login; eight-hour absolute server-enforced expiry. No automatic renewal, idle renewal, refresh token or remember-me. No idle timeout is introduced by 009; reconsider this before hosted use. |
| Request validation | Check session expiry/revocation, user disabled/verified status and credential version on protected requests; additionally check active membership for organization access. Reject expired credentials even when a cookie remains. |
| Logout | Revoke the current server session and clear its cookie using matching attributes. Owner and client upload sessions remain separate authorities. |
| Enumeration resistance | Registration, verification requests and recovery requests use generic account-existence-neutral responses. Invalid logins use generic credential errors and dummy hash verification for unknown users. Only correct credentials can yield a limited verification-required response; no workspace session for unverified or disabled users. |
| Send limits | 60-second cooldown and five sends/hour for each normalized-email and source-IP bucket. Enforce limits without exposing whether an account exists. |
| Login limits | Ten failures per 15 minutes for each normalized-email and source-IP bucket; no permanent lockout. |

The existing [application DDL](ddl/002-app.sql) already contains `users` with verified/disabled state and credential version, `user_credentials`, `owner_sessions` with 32-byte digests/expiry/revocation/version, and `account_tokens` with purpose/digest/expiry/consumption. Fixed session expiry fits these fields; idle expiry would require a separate design. 011 adds durable owner verification send events and restricted lifecycle helpers in app_0004, with socket-peer IP by default and explicit trusted proxy handling. 012 adds durable login-attempt reservations and restricted session helpers in app_0005; 014 adds separate recovery send/confirmation limits and atomic password/session helpers in app_0006. They cannot use process memory as the authority. 009 installs no dependencies and changes no schema.

Use PostgreSQL/server time for expiry and lock/consume tokens atomically. Commit registration before email delivery; delivery failure leaves a recoverable pending account with resend support. Do not pass secrets to workflow, logs or audit. Registration and verification request/confirmation are live APIs; login/logout/current account are live in 012; recovery request/confirmation are live in 014. The application API owns them; 008's immutable HTTP releases do not claim these routes are live.

### Browser session and local transport

Owner session secrets travel only in host-only HttpOnly SameSite=Lax cookies, Path=/, without Domain. HTTPS uses Secure and cookie name `__Host-xs_owner`; the explicit local HTTP exception uses a distinct `xs_owner_local` cookie without Secure. Browser web storage must not retain tokens. Use Starlette cookie helpers for the opaque identifier; signed client-side SessionMiddleware does not replace the revocable PostgreSQL session.

Unsafe browser requests, including registration, login, logout and token confirmations, require exact configured Origin validation plus synchronizer CSRF proof in a custom header. Provide a short-lived pre-login CSRF context, rotate it at login and bind authenticated proof to the session. Reject absent/mismatched proof before mutations. SameSite alone is insufficient; safe GETs never verify accounts, consume tokens or reset passwords. Any credentialed CORS configuration must allow exact trusted origins only.

The required local acceptance path uses the existing same-origin frontend `/api` proxy with an explicit loopback HTTP opt-in. This is an account transport policy, not a setting already implemented in the diagnostic. The future account configuration must enforce all of these guards:

- Enable insecure owner cookies only through explicit opt-in in `local` or `test`; reject the opt-in in `development`, `staging` or `production`.
- Validate the complete configured browser origin (scheme, host and port); permit HTTP only for explicitly listed `localhost` or loopback IP origins, never wildcard or non-loopback origins. Bind published host ports to loopback; trust proxy forwarding only from configured trusted proxies.
- Outside this exception, require HTTPS browser account traffic and Secure cookies; reject insecure settings at startup. Internal container HTTP behind a trusted TLS terminator does not authorize insecure browser traffic.
- Keep the current database-free health/demo behavior intact. No local CA, HTTPS gateway or hosted TLS deployment is added by 009. Hosted deployment must supply TLS termination separately.

Email links use the configured allowlisted public origin, never a request Host header. Carry account tokens in URL fragments; the future owner page removes the fragment promptly and submits the token with explicit user action using POST and CSRF proof. Do not put tokens in query strings/access logs or load third-party resources on token pages. Use `Referrer-Policy: no-referrer`.

Deliver actual server-generated verification/recovery messages through Mailpit on the private Compose network, with the developer inbox exposed only on loopback. External email-provider/domain setup is outside required local acceptance. Test identities use synthetic names and `.test` addresses. Runtime secrets remain securely generated; tests inject clocks without code-disclosure or verification-bypass endpoints. Mailpit access is a developer capability, not a client feature. Client intake retains its separate session policy below; this owner exception does not silently change upload-cookie requirements.

### Downstream acceptance and ownership

The [009 design](../../openspec/changes/archive/2026-11-01-decide-owner-onboarding-session-policy/design.md) records alternatives and trade-offs; the policy is a target contract, not evidence of runtime enforcement.

| Story | Required future evidence |
| --- | --- |
| [010 registration](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-010--implement-owner-registration-and-organization-creation) | Atomic creation/rollback, normalized duplicate identities, adaptive hashes, dependency pins and blocklist provenance. |
| [011 verification](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-011--verify-owner-email-through-the-local-inbox) | Real Mailpit links, expiry/reuse/wrong-purpose/replacement rejection and durable send limits. |
| [012 sessions](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-012--implement-owner-login-logout-and-sessions) | Cookie login/logout/current account, CSRF bootstrap/rotation, fixed expiry, credential fencing, durable login limits and rejected unsafe transport settings. |
| [013 authorization](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-013--enforce-organization-and-role-authorization) | Active membership checks, revoked-membership denial and cross-organization read/write rejection. |
| [014 recovery](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-014--implement-local-password-recovery) | Generic recovery, Mailpit delivery, one-use reset and atomic invalidation of all prior sessions. |
| [015 lifecycle](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-015--test-the-complete-owner-account-lifecycle) | Two synthetic organizations: register/verify/login/recover/logout; controlled-clock expiry, concurrent token use, CSRF/Origin failures and cross-organization denial. |
| [051 shell](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-051--build-the-authenticated-material-ui-shell) / [052 account UI](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-052--build-account-and-organization-onboarding-pages) | Accessible account validation and expiry states, safe token pages and API integration. The mock now covers owner signup/login/recovery alongside workspace/client intake. Its five-character password minimum is preview-only; real account APIs retain 15–128 characters. |

Policy checks cover the seven [owner requirements](../../openspec/changes/archive/2026-11-01-decide-owner-onboarding-session-policy/specs/owner-account-policy/spec.md): identity, verification/recovery, password handling, revocable sessions, browser/CSRF, local transport and abuse resistance. Runtime evidence for registration, verification, sessions and recovery is linked from 010–012 and 014; remaining checks stay with their owning stories. Story 009 records policy decisions without itself implementing those runtime stories.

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

## Registration implementation reference

Story 010 implementation and verification are tracked in [its task record](../../tasks/xSyncrAI-010.md). The [backend registration guide](../../backend/REGISTRATION.md) documents the pending-account API, pre-login CSRF, restricted persistence, hashing/blocklist evidence and cleanup. Verification API/email is documented in the [011 guide](../../backend/VERIFICATION.md); login sessions and account pages remain separate work.

Story 012 session APIs, concurrent reservation limits, CSRF rotation and explicit migration/cleanup are documented in [Owner sessions](../../backend/SESSIONS.md). Runtime verification evidence is tracked in [012](../../tasks/xSyncrAI-012.md); browser account pages remain 052.

Story 014 recovery request/confirmation, Mailpit reset links, durable limits and atomic session invalidation are documented in the [recovery guide](../../backend/RECOVERY.md), with verification in [014](../../tasks/xSyncrAI-014.md). Browser fragment handling and recovery pages remain 052.

### Referer-free owner proof bootstrap (052)

POST `/api/v1/auth/csrf` is the narrow proof-issuance exception to requiring an existing proof: it requires an exact trusted Origin and valid transport, an empty body and no Referer fallback before issuance. It confers no owner or token authority. All account mutations retain their matching proof and exact Origin requirements. GET bootstrap remains compatible. This supports no-referrer verification/reset documents without weakening their privacy policy.

## Runtime owner business authorization

Story [013](../../tasks/xSyncrAI-013.md) supplies a shared guarded route API and transaction-bound owner authorization; see the [runtime guide](../../backend/AUTHORIZATION.md). Baseline reads permit owner/reviewer/viewer and baseline writes permit owner/reviewer. Endpoint-specific rules can narrow those permissions; they do not create team administration or payment authority. Session, current credential/user state, selected membership and role are checked in the same transaction as business access, with locks defining the ordering against revocation. Earlier `/auth/me` success or a browser organization selector alone grants no authority.

Missing/invalid owner credentials return 401; valid identities without selected membership/permission return 403. Missing and foreign resources inside an authorized organization both return 404 before file access or workflow dispatch. Mutations require exact trusted Origin and session-bound CSRF. Upload/pre-login/account-action credentials are separate and cannot grant owner authority. All new business routes must use the shared guard and scoped lookups; unclassified routes fail closed.

The user confirmed a narrow public diagnostic exception during 013 planning: health/discovery and the existing sample connectivity graph remain credential-free and database-independent. This exception permits no tenant data, file processing, durable analysis or decisions. Future business workflow operations require owner authorization at the application boundary and an explicit restricted service boundary before client exposure; the browser never forwards owner cookies to workflow.

Downstream adoption and route-specific denial evidence belong to [xSyncrAI-022](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-022--implement-owner-batches-and-file-staging), [xSyncrAI-024](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-024--normalize-structured-records-and-source-metadata), [xSyncrAI-026](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-026--record-intake-audit-and-field-provenance), [xSyncrAI-028](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-028--create-owner-managed-client-upload-requests), [xSyncrAI-030](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-030--implement-code-verification-expiry-and-throttling), [xSyncrAI-032](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-032--implement-client-file-upload-and-one-time-submission), [xSyncrAI-036](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-036--implement-case-list-and-detail-apis), [xSyncrAI-037](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-037--implement-validated-corrections-and-evidence-links), [xSyncrAI-038](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-038--submit-immutable-analysis-requests), [xSyncrAI-039](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-039--implement-sync-dispatch-and-result-import), [xSyncrAI-040](../delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-040--implement-scoped-reviewer-decisions). Shared test routes verify the boundary but do not establish actual file-download/storage, real client-session lifecycle or durable workflow acceptance. Story 013 must retain pending endpoint acceptance until those routes provide evidence; no dependent story is completed by this foundation.

## Owner file staging runtime

022 applies the 013 owner business guard to organization-scoped batch creation, inspection and bounded file transfer. Preflight commits a private transfer reservation; admission repeats current session/membership/CSRF checks in its database transaction. Files remain private and staged, including after authority loss, and cannot be previewed or parsed before 023 validation. The owner envelope adopts 10 files, 10,000,000 bytes per file and 50,000,000 aggregate file bytes for this slice. These are owner admission bounds; client request policy and later detected-type/scanning controls remain separate. See [the API and recovery guide](../../backend/INTAKE.md) and [demo reset containment](../../localdev/README.md#owner-evidence-and-demo-reset).


### Evidence validation execution (023)

The approved validation execution model uses the Linux/Compose application API lifecycle with durable per-document claims and bounded isolated parser subprocesses. Native host diagnostics and private staging remain available with validation disabled. Admission identities and replay mappings remain stable across later per-file outcomes; normalization remains 024. See [validation setup and handoff](../../backend/INTAKE.md#automatic-validation-023) and the [023 task record](../../tasks/xSyncrAI-023.md) for implementation/verification status.
