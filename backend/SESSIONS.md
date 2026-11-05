# Owner sessions

Story [012](../tasks/xSyncrAI-012.md) implements login/logout/current owner identity under the [account policy](../docs/architecture/xSyncrAI-Accounts-and-Intake.md). Authenticated navigation is delivered by 051, account pages by 052 and recovery API/email by 014; full record/file route coverage remains 013. The current mock includes owner account screens.

## Explicit setup and API flow

Use the registration/verification setup in [REGISTRATION.md](REGISTRATION.md) and [VERIFICATION.md](VERIFICATION.md). Explicitly upgrade the application database through `python -m database.manage upgrade --config <private-target-profile> --history app` from the repository root using the backend interpreter. app_0005 adds login reservations and session-bound proof storage. Startup never migrates. Only the auth capability profile is mounted in the API; no administrative credentials are needed by runtime.

1. GET `/api/v1/auth/csrf` with the exact configured Origin (or the existing trusted Referer bootstrap fallback). Retain the pre-login cookie and keep returned `csrf_token` in page memory.
2. POST `/api/v1/auth/login` with `{email,password}`, the cookie, Origin and X-CSRF-Token. Password input is preserved exactly; email is trimmed/lowercased for lookup. Only verified enabled users receive a session. Incorrect/unknown/disabled credentials get generic 401; correct credentials for a pending user get 403 email_verification_required.
3. On 200 retain the HttpOnly owner cookie and replace in-memory proof with response `csrf_token`. The pre-login context is consumed. Response includes status authenticated and expires_at; the owner secret is never in JSON.
4. GET `/api/v1/auth/me` returns current user display data, fixed expires_at and active organization memberships. An empty list grants no organization authority. Every call rechecks expiry, revocation, account state and credential version. The reusable organization resolver additionally checks active membership; future business mutations must recheck in their own transaction.
5. After page reload GET `/api/v1/auth/csrf` with trusted browser context. With a valid owner cookie it rotates the session proof without renewing expiry. Latest proof wins across tabs; stale proof yields 403 and can be recovered with another bootstrap. Do not store proof or tokens in local/session storage. Registration and verification retain their pre-login requirements; log out before switching accounts.
6. POST `/api/v1/auth/logout` with current owner cookie, exact Origin and session-bound X-CSRF-Token. Success returns status logged_out, revokes only this session and clears the cookie. Invalid/expired sessions return 401; bad Origin/proof returns 403. A persistence outage returns 503 and does not claim successful logout or clear the only usable cookie.

Every response is no-store, with the shared safe error envelope and request correlation on failure. Malformed protected login input returns 422; unavailable persistence or hash capacity returns 503. Login body limit is 64 KiB and password length is 15–128 Unicode characters. The provisioning password blocklist is not reapplied at login.

## Cookies, expiry and limits

Sessions are random 32-byte opaque secrets, stored only as SHA-256 digests, with separate proof digests. Eight-hour absolute expiry uses database time; there is no renewal, refresh token or remember-me. HTTPS cookie `__Host-xs_owner` is Secure, HttpOnly, host-only, SameSite=Lax and Path=/. Only explicit local/test loopback HTTP uses `xs_owner_local` without Secure. Duplicate owner cookies grant no authority. Client upload and pre-login secrets cannot authenticate an owner.

Durable attempt reservations count unresolved and failed logins in both normalized-email and trusted source-IP buckets. At most ten are admitted per rolling 15 minutes. Ordered bucket locks cover short transactions only; Argon2 verification runs outside transactions with bounded concurrency and dummy work for unknown users. A success releases only its reservation; crashes and capacity failures conservatively count until expiry. Expired attempts cannot finalize a session. 429 includes Retry-After between 1 and 900 seconds; no permanent lockout is introduced. State survives API/DB restart and is shared across processes.

The peer-IP/trusted-proxy policy from 011 applies. The default Compose proxy shares one IP bucket; do not trust arbitrary forwarded headers. Uniform errors and dummy hashing do not guarantee equal end-to-end response timing.

## Cleanup, migration and rollback

From `backend/`, `.venv/bin/python -m src.account_cleanup --config <auth-profile>` removes at most 1000 expired login reservations per invocation alongside existing pre-login/verification cleanup. Session expiry/revocation is enforced independently of cleanup. Session rows remain available for lifecycle evidence; expired/revoked cookies never restore authority.

app_0005 revokes any preexisting owner sessions and fills their new proof field with an inert digest. Pending users, credentials, organizations and memberships are preserved. Apply the migration before deploying session-aware code. Downgrade requires a harness-owned disposable database marker/token, like the existing migration guard; ordinary developer databases cannot be downgraded by this command. Stop auth traffic before any rollback. A disposable downgrade/re-upgrade discards login limits and revokes prior sessions; normal deploy/restart never resets limits. Runtime roles cannot write auth tables directly, perform DDL, assume the helper role, or read workflow/evaluation data.

## Verification

Run from the repository root:

```bash
backend/.venv/bin/python -m database.verify_sessions
backend/.venv/bin/python scripts/verify_owner_sessions.py
```

These commands own their disposable PostgreSQL/Compose targets; they never accept a developer reset target. The first checks fresh/upgrade/downgrade catalog parity, concurrent admission, interrupted/expired finalization, credential and membership fences, one-use pre-login proof, independent sessions and real restricted-role isolation. The second checks real HTTP through the local UI proxy, restart persistence and safe logs. Controlled expiry tests change only disposable fixture rows through admin access; there is no runtime clock or auth-bypass endpoint. Run backend `make check` and the aggregate contract check for regression/export validation. Browser account page acceptance remains pending 052.

052 uses POST auth/csrf under no-referrer throughout the SPA, including shared shell logout. GET retains existing Origin/Referer compatibility. See the [account-page guide](../frontend/ACCOUNTS.md) for real login/verification/recovery and safe session entry.
