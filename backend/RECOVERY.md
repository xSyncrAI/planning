# Owner password recovery

Story [014](../tasks/xSyncrAI-014.md) delivers recovery API/email under the [account policy](../docs/architecture/xSyncrAI-Accounts-and-Intake.md). 052 implements browser pages with fragment scrubbing and accessible link states; see the [account-page guide](../frontend/ACCOUNTS.md). The [mock walkthrough](../mocks/README.md#owner-login-and-account-preview) shows the intended forgot-password → check-inbox → new-password → sign-in flow. Its five-character minimum is preview-only; real passwords remain 15–128 Unicode characters.

## Setup and request

Use the existing [registration](REGISTRATION.md), [verification](VERIFICATION.md) and [session](SESSIONS.md) configuration. Explicitly migrate app_0006 before using recovery:

```bash
backend/.venv/bin/python -m database.manage upgrade --config <private-target-profile> --history app
```

Run that command from the repository root. Only the restricted auth capability file is mounted into runtime; administrative profiles are for explicit tools. Startup never migrates and health/demo do not require account configuration. Mailpit remains private with its developer inbox exposed on loopback; synthetic `.test` identities only.

Obtain proof using GET `/api/v1/auth/csrf` with the configured exact Origin (or the existing trusted Referer bootstrap fallback). Keep returned proof in page memory. A signed-out browser receives a pre-login cookie; a signed-in browser receives proof bound to its current owner cookie. Recovery accepts either matching context. A wrong proof for a live owner cookie cannot fall back to pre-login; ambiguous cookies/headers are rejected. Invalid/expired owner cookies can use freshly bootstrapped pre-login proof.

POST `/api/v1/auth/recovery/request` with `{email}`, Origin and X-CSRF-Token plus the matching cookie. Every valid account-existence state receives 202 `{status: "recovery_requested"}`, including unknown, disabled and suppressed accounts. Only an enabled user with a password credential receives mail at its stored address; pending users may recover but remain unverified. Requests never change passwords or revoke sessions.

Mail contains a configured-origin `/reset-password#token=...` link expiring in 30 minutes. A resend replaces earlier reset links only; email-verification tokens remain separate. Token secrets are random 32-byte values stored only as digests. Issuance commits before SMTP; delivery failure returns the same generic response, records only a static warning and permits a later admitted resend. No automatic delivery queue or retry is provided; uniform responses do not promise constant end-to-end timing.

## Confirmation and fresh login

POST `/api/v1/auth/recovery/confirm` with `{token,password}`, exact Origin, matching proof and cookie. A successful response is 200 `{status: "password_reset"}`. Token consumption, hash replacement, advancement of both credential versions and revocation of every owner session commit atomically. Account identity, profile, verification and memberships are preserved. A pending owner must still verify before sign-in. The initiating owner cookie is cleared if present; other devices' retained cookies fail server checks. No automatic login occurs. Obtain a fresh pre-login proof and log in with the new password.

Passwords preserve their complete input, including spaces, and use the existing offline compromised-password list and bounded Argon2id provisioner. Hashing runs outside database transactions. Length/policy failures return safe 422 without consuming the token; missing/corrupt blocklist or hash capacity returns 503. Invalid/expired/replaced/consumed/wrong-purpose links and disabled identities return 400 invalid_reset_token. Invalid Origin/CSRF/transport returns 403 forbidden. Missing persistence/mail configuration returns safe 503. Every response uses no-store and shared request correlation; errors contain codes rather than submitted values.

The 052 reset page removes the URL fragment promptly, retains the token only in memory, loads no third-party resources, uses no-referrer and submits only after explicit user action. Opening a link or issuing GET never sends mail or resets a password. There is no runtime token-return, time-control or verification-bypass endpoint.

## Limits, cleanup and rollback

Recovery sends enforce a 60-second normalized-email cooldown and five admitted requests per rolling hour in each normalized-email/source-IP bucket, including unknown/ineligible identities. These counters are separate from verification and login. Suppression stays generic 202 and neither replaces tokens nor sends mail.

Confirmations admit at most ten failed/unresolved attempts per rolling 15 minutes in each submitted-token-digest and trusted source-IP bucket before hashing. Shared durable reservations prevent parallel overshoot and survive restart. Success releases only its reservation; crash/capacity/policy failures count conservatively until expiry. Expired reservations cannot finalize. 429 rate_limited includes Retry-After from 1 through 900 seconds. Existing explicit trusted-proxy handling applies; the default local frontend proxy shares one IP bucket and arbitrary forwarding headers cannot select a bucket.

From `backend/`, run `.venv/bin/python -m src.account_cleanup --config <auth-profile>` explicitly. Recovery cleanup removes at most 1000 records per table per call: send events older than one hour, attempts older than 15 minutes, and reset-purpose tokens expired or consumed. It preserves live records and verification tokens. Expiry/revocation do not depend on cleanup.

Migration app_0006 adds recovery helpers/control tables with forced RLS and narrow auth execution grants. Runtime cannot directly write account tables, perform DDL, assume the helper role or read workflow/evaluation data. Downgrade is guarded by harness-owned disposable provenance. Stop recovery traffic before rollback; it consumes outstanding reset links but preserves changed passwords, advanced versions and revoked sessions. Re-upgrading cannot resurrect an old link or session. Ordinary restart/deploy never resets abuse history.

## Verification

From the repository root:

```bash
backend/.venv/bin/python -m database.verify_recovery
backend/.venv/bin/python scripts/verify_owner_recovery.py
backend/.venv/bin/python scripts/contracts.py check
```

Database and Compose verifiers own their disposable targets and remove only those resources. The recovery Compose verifier uses the existing host administrative helpers and a private temporary Compose copy: PostgreSQL receives a generated disposable environment password, and the API receives only its auth profile through a root-owned file copy. This avoids Docker Desktop secret-bind creation stalls; production Compose and its read-only secret mounts are unchanged. They cover lifecycle, limits, concurrency, rollback, privilege isolation and real Mailpit/proxy behavior. Controlled expiry changes disposable fixture rows with admin access only. Backend `make check` supplies API/unit/export regression checks; aggregate database checks include prior registration/verification/session behavior. Browser account acceptance remains 052, and full cross-organization record/file coverage remains 013/015. HTTP candidate 2.2.0 follows the existing immutable-candidate/consumer process and still requires review.
