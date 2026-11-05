# Owner registration (xSyncrAI-010)

The API now accepts registration into PostgreSQL. It creates a pending, unverified
user, password credential, organization and owner membership atomically. No email,
verification token or owner session is issued by registration. The separate [011 verification API](VERIFICATION.md) sends email; sessions remain 012.
Account pages are implemented in 052 from the current owner account mock; see the [account-page guide](../frontend/ACCOUNTS.md).

## Configure and exercise

`./scripts/compose.sh` explicitly migrates before dependency checks. It supplies
only an auth capability export to the API. All published ports remain loopback.
The local browser origin is `http://127.0.0.1:5173` (or `SYNCRAI_UI_PORT`); use the
same-origin frontend `/api` proxy. Local HTTP is explicitly opted in by Compose.

For a host API set these in its private environment (adjust origins to the UI):

```dotenv
SYNCRAI_ACCOUNT_DATABASE_FILE=/absolute/private/auth.json
SYNCRAI_ACCOUNT_LOCAL_HTTP=true
SYNCRAI_ACCOUNT_PUBLIC_ORIGIN=http://127.0.0.1:5173
SYNCRAI_ACCOUNT_TRUSTED_ORIGINS=["http://127.0.0.1:5173"]
```

The capability JSON has `host`, `port`, `database`, `capability` (`auth` only),
`username` and `password`, using the restricted auth login provisioned by database
setup. Never use administrator/migration credentials. Account connections are
lazy, bounded to one pooled connection per API process and have a three-second
connect deadline and five-second SQL timeout. No startup migrations occur.
Unconfigured/unavailable account persistence gives safe 503 responses while
health/demo startup remains database independent.

From a page served on a trusted origin, this browser-console example exercises
real registration using synthetic values:

```javascript
const {csrf_token} = await fetch('/api/v1/auth/csrf', {
  credentials: 'same-origin'
}).then(r => r.json());
await fetch('/api/v1/auth/register', {
  method: 'POST', credentials: 'same-origin',
  headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf_token},
  body: JSON.stringify({name: 'Synthetic Owner', organization_name: 'Synthetic Org',
    email: 'owner@example.test', password: 'synthetic glacier moon 81'})
}).then(r => r.json());
```

Bootstrap accepts exact trusted Origin or, when Origin is absent on this safe GET,
a trusted Referer origin. Registration requires exact Origin and bound cookie plus
proof; no unsafe request fallback to Referer or forwarded headers is used. The
cookie is host-only HttpOnly SameSite=Lax, Path=/, with 15-minute expiry. HTTPS uses
Secure `__Host-xs_prelogin`; explicit local/test HTTP uses `xs_prelogin_local`.
Proof stays in page memory. Store digests only. Rebootstrap replaces the context;
validation retries reuse it until expiry. 012 must rotate/bind authenticated CSRF.
No permissive CORS is installed. Insecure hosted settings fail at startup.

New and duplicate valid registrations both return 202
`{"status":"registration_received"}`. Duplicate requests cannot alter credentials
or create another organization. Lost-response retries use the same email. Invalid
requests use safe 422 envelopes, origin/proof failures 403, unavailable dependencies
503, and unexpected failures 500, with correlation UUIDs and no input values.
Bodies are bounded to 64 KiB before JSON parsing/hashing. Names are nonblank and
bounded to 4096 characters. Email syntax is checked offline; identity uses trim and
complete-address lowercase, preserving display case and dots/plus tags.

## Password policy and asset

15–128 Unicode characters; preserve spaces and the complete input. No composition
rules. `pwdlib[argon2]` 0.3.0 and `email-validator` 2.3.0 are locked; transitive
Argon2 versions are in `poetry.lock`. Each hash has its own random salt. Explicit
Argon2id parameters are 65536 KiB, three iterations, parallelism four. Two concurrent
hash operations per process are allowed; saturation gives 503. Hashing runs in
worker threads outside transactions, including duplicate registrations.

The [blocklist manifest](src/password_data/manifest.json) records pinned source,
MIT license, source checksum, coverage and asset checksum. All 10,908 eligible
length entries from the million-password corpus are stored as SHA-256 values for
exact UTF-8 comparison. Other lengths fail independently. This is finite coverage,
not all breached passwords. No passwords are sent to an external service. Missing
or corrupt data disables registration safely; diagnostics remain available.

Measured November 1, 2026 on macOS 26.6.2 arm64, 20 hashes at concurrency two:
median 63.60 ms, p95 78.48 ms, process peak RSS 163,414,016 bytes (155.8 MiB).
This is a local hardware measurement; remeasure for a different deployment:

```bash
cd backend
.venv/bin/python -m src.password_benchmark
```

## Cleanup and verification

Bootstrap deletes up to 1000 expired contexts. For idle systems, schedule this
explicit bounded cleanup using the same auth-only capability; repeat as needed:

```bash
cd backend
.venv/bin/python -m src.account_cleanup --config /absolute/private/auth.json
```

Run backend `make check` for unit/HTTP/contract checks and `make db-check` for
harness-owned disposable PostgreSQL baseline and registration acceptance. The
suite tests atomic rollback, real restricted logins, concurrent duplicates,
CSRF persistence/expiry and real API requests. Never target a persistent developer
database for destructive tests. Keep deployed account records on application
rollback; schema rollback requires a reviewed forward fix.

Real network/container acceptance: from the repository root run `backend/.venv/bin/python scripts/verify_registration.py`. It creates and removes its own Compose project and volumes; it accepts no existing target. Docker must be available. HTTPS deployments must configure a trusted TLS terminator and trusted proxy headers explicitly; direct insecure requests with an HTTPS Origin are rejected.

## Referer-free bootstrap (052)

POST `/api/v1/auth/csrf` takes an empty body and requires one exact trusted browser Origin before persistence. No prior proof is required only for issuance; registration and every other account mutation retain matching proof plus Origin. POST has no Referer fallback. A nonempty body returns safe 422; untrusted/missing/null/duplicate Origin returns 403 without cookie/proof mutation. Proof shape, no-store, owner rotation without renewal and 15-minute pre-login cookie rules match GET, whose behavior is preserved. Use POST on no-referrer account pages and for shared shell logout. No database migration is needed.
