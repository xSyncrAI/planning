# Design

## Context

See [proposal](proposal.md) for motivation and [delta](specs/owner-account-policy/spec.md) for observable behavior. Dependencies 011/012 are Done. The [account design](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md) already defines purpose-separated 30-minute reset tokens, resend replacement, generic responses and atomic all-session invalidation. Recovery routes and persistence helpers are absent.

Existing foundations: `AccountStore` calls restricted security-definer functions; account_tokens already accepts reset_password; user_credentials and users each carry a credential version; owner_sessions is fenced by that version. app_0005 serializes login admission/finalization, and its finalizer rechecks versions after hashing. `PasswordService.hash` applies the maintained offline blocklist and bounded Argon2id provisioning. VerificationMail and `source_ip` provide Mailpit delivery and explicit trusted forwarding. GET auth/csrf returns pre-login proof or rotates proof bound to a live owner session. The existing verification_input helper accepts pre-login proof only, so it cannot be reused unchanged for a reset link opened in an already signed-in browser.

The mock's `recover` → `sent` → `reset` → `login` screens and [walkthrough](../../../../mocks/README.md#owner-login-and-account-preview) now establish the proposed interaction: generic email confirmation, explicit password submission, then fresh sign-in. Its in-memory password change, mail shortcut, five-character minimum and simulated timing are prototype mechanics. The user requested the five-character change only for the mock; real recovery keeps 15–128 characters. The account design's sentence saying no owner screens exist is now stale; update that handoff description during implementation, without rewriting historical decisions.

## Goals / Non-Goals

**Goals:** Complete a real local backend recovery flow, preserve account/membership identity, guarantee atomic revocation across devices and concurrent logins, and supply stable contracts for 052.

**Non-Goals:** Implement React pages or live token-fragment handling (052), authenticated navigation (051), full organization route coverage (013), external email-provider setup, password change using the old password, MFA or administrative account recovery. No workflow/model access to account data is introduced.

## Decisions

### 1. Explicit API and eligibility

Add POST `/api/v1/auth/recovery/request` with exactly `{email}` and POST `/api/v1/auth/recovery/confirm` with exactly `{token,password}`. Use existing email normalization, body cap of 64 KiB, SecretStr fields, safe manual validation and correlated shared error envelopes. Request returns 202 `{status: "recovery_requested"}` for every valid account-existence state, including suppression. An enabled user with a password credential is eligible, including an unverified account; resetting a password never changes verified_at or disabled_at. Disabled users and identities without a password credential receive no token/mail. This preserves pending account recovery without using reset as email verification.

Confirm returns 200 `{status: "password_reset"}`. Use 400 invalid_reset_token for malformed/unknown/expired/consumed/replaced/wrong-purpose tokens or disabled users, 422 validation_error for malformed input/password rejection, 403 forbidden for browser protection, 429 rate_limited for confirmation admission and 503 dependency_unavailable for configuration/persistence/hash capacity failures. All use no-store. Establish precedence: browser protection, structural body validation, token syntax, confirmation admission, password policy/hash, then atomic token/account validation. Password policy errors therefore do not disclose whether a syntactically valid token exists. Failed policy checks never consume a reset token, though their admitted attempt stays counted.

No confirm-password API field is needed: 052 performs the matching-field interaction before submitting one password, while the API enforces the actual policy. Alternative: automatically verifying a pending user or issuing an owner session on reset would silently broaden authority and contradict existing policy.

### 2. Separate durable issuance controls and committed mail

Add recovery send events in app_0006 with normalized-email/source-IP/time indexes, forced RLS and narrow auth helpers. Under ordered recovery-email then recovery-IP locks, enforce 60-second email cooldown and five admitted sends per rolling hour in each email/IP bucket. Record admission even for unknown or ineligible identities. Separate recovery counters and namespaces from verification to avoid a resend in one flow consuming or replacing the other flow's token; login limits also remain unchanged.

For an eligible account, lock the user, invalidate unconsumed reset_password tokens only and insert a new 32-byte cryptographically generated token digest with database-time 30-minute expiry. Return the stored recipient through the restricted capability; commit before SMTP. Extend the existing transport with an explicitly recovery-specific subject/body/link while preserving verification behavior and settings. Use the configured allowlisted origin and `/reset-password#token=<secret>`; never build from Host, query strings or forwarded host headers. SMTP failure logs only a static safe warning and returns the same 202. A later admitted resend recovers; no automatic delivery queue/retries are added. The configured mail dependency is checked uniformly before issuance; missing configuration yields 503 regardless of email existence.

### 3. Three-stage confirmation bounds expensive work

After browser/input/token-syntax checks, compute the token SHA-256 digest. In a short transaction reserve a confirmation attempt under ordered reset-token-digest then reset-IP locks. Count failed and unresolved reservations in the rolling 15-minute window; reject when either bucket has ten, before Argon2 work. Return a random attempt identifier; do not reveal account existence. Retry-After uses the later bucket release time, rounded up and clamped to 1–900 seconds. Unknown but well-formed tokens use the same admission/hash path. Malformed tokens return the generic invalid-token error without hashing.

Release the connection and call the existing bounded PasswordService.hash on the full untrimmed password, including blocklist verification. No raw password enters PostgreSQL. Capacity/blocklist failures return safe errors, leave the token untouched and conservatively retain the reservation. Finalize through a narrow function that requires the still-live, unresolved attempt bound to that submitted digest and a valid adaptive hash. Under the same bucket locks, serialize user/token changes, recheck expiry/purpose/eligibility and browser context, and commit reset at most once. Finalization after the 15-minute reservation boundary fails generically and cannot reset. Success releases only its reservation; unsuccessful or abandoned attempts count until expiry. Explicit bounded cleanup removes expired attempt rows.

Alternatives: in-memory counters fail across restarts; recording failures after hashing permits concurrent overshoot; holding row locks during hashing creates long transactions. Durable reservations intentionally count interrupted work conservatively, as delivered login admission already does.

### 4. One atomic reset, with a shared user serialization point

Resolve a reset token's candidate user without consuming it, then lock the user before the current token and session rows; re-read the token under lock and use current database time after locking. Request/resend uses the same user serialization point. Confirming twice permits one winner; resend/confirm races either replace before confirmation or issue a new token after the committed reset. Any message delivered later for an obsolete token simply produces the generic invalid-link result. Do not revoke valid sessions merely on request/resend.

A successful transaction replaces the password hash; advances users.credential_version and the password credential's version to the same next value; consumes every remaining reset token for that user; and sets revoked_at on all their owner sessions. Preserve user id, display/profile data, verification state, memberships and verification-purpose tokens. Do not clear existing login failures as a side effect. Rollback at any write preserves the old hash/versions/token/session state as one unit. Numeric version overflow fails safely with rollback.

This composes with app_0005 finish_login: a login finalized first is revoked by reset; one finalized afterward sees its stale credential snapshot and fails. Even if the password later returns to an earlier value, advanced versions prevent stale work from issuing authority. Reset/verification and reset/logout/proof-rotation races must follow compatible lock ordering: never add a session→user locking path opposite reset's user→session order. An already authorized request is not retroactively undone, but subsequent authentication checks must fail after commit.

### 5. Browser context while signed in or out

Add recovery-specific input validation that reuses existing exact Origin/transport/cookie parsing and constant-time proof comparisons, supporting either a bound pre-login context or an active owner session with its matching proof. If a valid owner cookie is present, require its owner proof; do not downgrade a wrong session proof to a pre-login match. An expired/invalid owner cookie may use a fresh pre-login bootstrap. Reject ambiguous cookies/headers. Recheck the chosen proof/context in finalization before reset mutation, following the lock order above. GET bootstraps proof only and never sends mail, validates reset authority or consumes a token.

On success, clear the initiating owner cookie with matching attributes if present, issue no owner session, and require a fresh CSRF bootstrap and login. Every other device's cookie can remain in its browser but fails server-side. The future 052 `/reset-password` page removes the fragment promptly, keeps the token only in memory, avoids third-party resources, sets no-referrer and requires explicit POST submission. Mailpit developers may inspect synthetic messages; the API never exposes a token-return or bypass endpoint. Actual page behavior and accessible invalid/expired/replayed link states remain 052 acceptance.

### 6. Least privilege, compatibility and evidence

app_0006 adds only required recovery events/reservations and helper functions; reuse account_tokens and existing identity/session tables. Grant xs_auth execute on narrow issuance/admission/finalization/cleanup functions, give only the necessary column/table operations to the gate role, fix search paths and revoke PUBLIC execution. Runtime roles remain nonowners without row-security bypass or direct table-write grants. Update catalog expectations and migration verifiers, preserve earlier revisions and releases, and extend explicit account cleanup with per-table batch limit 1000. Cleanup must not delete live tokens/reservations or verification records.

Target additive HTTP candidate 2.2.0 after CURRENT 2.1.0, subject to comparator evidence; include request/response schemas, endpoint-specific safe errors, Origin/CSRF parameters, no-store, Retry-After and examples. Use the existing publisher/consumer tooling; CURRENT tracks the immutable candidate, whose manifest remains candidate until review. Account startup remains opt-in and database-independent for health/demo; no startup migrations. Add a backend recovery guide and update owning account/API/setup links when implementation delivers behavior.

## Risks / Trade-offs

- Mail timing can differ by recipient eligibility → identical request status/body and static safe logs; no constant end-to-end timing guarantee is asserted.
- A shared local proxy IP may throttle multiple owners → reuse 011's explicit trusted-proxy policy; never silently trust spoofable forwarding headers.
- Reset hash work competes with login/registration → reuse the existing bounded hashing slots and durable admission before hashing; safe 503 overload, no token consumption.
- Signed-in reset starts with a proof that reset itself invalidates → validate it before mutation, clear the initiating owner cookie after commit and require fresh bootstrap/login.
- Global session revocation and resend/login races can deadlock or leave partial authority → fixed compatible lock order, one user serialization point, rollback injection and independent-connection race tests.
- The historical localdev demo-scope guard compares backend/database paths to fixed commit 3a9362b → report that known mismatch separately if it recurs; do not rewrite the unrelated guard or hide a failure.

## Migration Plan

1. Verify fresh-to-head and populated app_0005→app_0006 upgrades on disposable PostgreSQL, including preservation of existing users, credentials, sessions and verification tokens before an actual reset. Add catalog/grant parity and guarded downgrade/re-upgrade checks.
2. Explicitly migrate before deploying the recovery-enabled API. Existing registration, verification and sessions continue working; health/demo need no account configuration. Startup does not migrate.
3. Verify expiry boundaries, replacement/replay/wrong-purpose, pending/disabled users, generic request outcomes, send/confirm limits across restarts, invalid password retry, atomic rollback and reset/resend/login races. Use fixture-row time changes through disposable admin only; no runtime clock endpoint.
4. Run an isolated Compose acceptance command: register/verify, obtain multiple cookie sessions, request real Mailpit reset, confirm, prove all old cookies and the old password fail, then prove the new password works only after fresh login. Cover proof contexts, outage/restart/delivery failure and secret-free API/proxy/workflow logs. Browser page acceptance stays 052.
5. Rollback requires stopping recovery traffic and the existing disposable-provenance downgrade guard. Preserve changed passwords/advanced versions/revoked sessions; never restore old credentials or resurrect sessions. Downgrade consumes outstanding reset tokens before removing recovery helpers/control tables, preventing an old link from resurfacing after re-upgrade. Normal restart/deploy never resets abuse history.

## Open Questions

No blocking product decisions remain for review. Exact helper/verifier names can follow existing conventions during apply. The mock/API password difference is explicit and intentionally preserved; broadening the five-character minimum to the real API requires a separate policy decision.
