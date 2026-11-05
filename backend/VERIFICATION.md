# Owner email verification (011)

Story 011 delivers API/email only. Story [052](../tasks/xSyncrAI-052.md) owns
all account pages, including `/verify-email`. The real page scrubs the fragment and requires explicit confirmation. No verification bypass is provided.

## Local setup and API contract

Use the existing [registration setup](REGISTRATION.md) and explicit migration
commands. Application head is `app_0004`; startup never migrates. Upgrade an
existing initialized target with `python -m database.manage upgrade --config
/private/target.json --history app` from the repository root using the backend
interpreter. Historical migrations and HTTP releases remain immutable.

Compose configures `SYNCRAI_ACCOUNT_SMTP_HOST=mailpit`; SMTP port defaults to 1025,
sender to `no-reply@xsyncrai.test` and timeout to five seconds. Mailpit SMTP stays
private; its inbox is http://127.0.0.1:8025 (or configured loopback port). For host
execution, configure an explicitly reachable private test SMTP target. Use only
synthetic `.test` identities. SMTP configuration is optional for diagnostic
startup; missing mail config makes send requests fail safely with 503.

1. Bootstrap `GET /api/v1/auth/csrf` with the configured exact Origin, retaining
   the bound HttpOnly cookie and in-memory proof as documented for registration.
2. Register, then separately POST `/api/v1/auth/verification/request` with
   `{"email":"owner@example.test"}`, the cookie, exact Origin and X-CSRF-Token.
   Initial send and resend use the same route. Registration itself sends no mail.
3. Expect 202 `{"status":"verification_requested"}` for every valid account
   state and suppression outcome. Inspect the real local message in Mailpit.
4. The page receives `/verify-email#token=<secret>`. For API acceptance,
   retain the secret privately in memory and POST it as `{"token":"..."}` to
   `/api/v1/auth/verification/confirm` with the same browser protections.
   Never print tokens or put them in query strings, command arguments or logs.
5. Success is 200 `{"status":"email_verified"}`. Invalid, malformed, expired,
   replaced, consumed or wrong-purpose tokens receive 400
   `invalid_verification_token` in the shared envelope shape. Invalid outer input
   gets 422; failed Origin/proof gets 403; unavailable persistence gets 503.

Verification never creates a session, changes credentials or authorizes a client
uploader. Login/session behavior remains 012; client-request HTTP authorization
remains downstream. Existing storage gates deny unverified organization access.

## Delivery, limits and proxy trust

Tokens expire after 24 hours by database time; only SHA-256 digests persist.
Each admitted resend atomically replaces previous verification tokens. Each
normalized email has a 60-second cooldown and five admitted requests per rolling
hour; each source IP also has five per hour. Unknown, verified and disabled
identities count toward admission. Suppressed requests neither send nor replace.
The shared database enforces limits across processes/restarts.

Issuance commits before SMTP. Timeout/failure leaves the account pending and
returns neutral 202; operators see a secret-free warning. A process exit can lose
mail. There is no automatic delivery retry: resend after cooldown generates a new
link. Admitted failed sends consume quota. Old messages can arrive after new
ones, but only the current token can verify.

Uvicorn must run with `--no-proxy-headers` (provided by Docker, Makefile and the host launcher) so
untrusted forwarding cannot rewrite the peer before throttling. By default the
socket peer supplies the IP. `SYNCRAI_ACCOUNT_TRUSTED_PROXIES` accepts a JSON list
of explicit proxy CIDRs, never `/0`; only a trusted immediate peer permits a
bounded, validated X-Forwarded-For chain, traversed from the trusted side. The
current frontend proxy does not append verified forwarding information, so
Compose intentionally uses the conservative shared frontend-proxy IP bucket.
Do not trust arbitrary incoming browser forwarding headers. A hosted proxy must
sanitize/append forwarding and have an explicit narrow trusted-network config.

## Maintenance and verification

The existing auth-only cleanup command also removes at most 1000 expired owner
send events and 1000 consumed/expired verification tokens per invocation. It does
not remove accounts, reset-purpose tokens or active verification tokens. Schedule
explicit cleanup as needed; runtime startup does not perform maintenance.

`backend/.venv/bin/python -m database.verify_verification` creates its own
PostgreSQL container and checks restricted grants, upgrade/downgrade, concurrency,
expiry, rollback and throttling. `backend/.venv/bin/python
scripts/verify_owner_verification.py` builds a disposable Compose project and
checks real Mailpit/proxy HTTP and recovery. Both clean up only their own targets;
neither accepts a developer database for reset. No token/expiry bypass endpoints
exist; clock adjustments are privileged test fixtures inside disposable databases.

052 no-referrer pages use the additive exact-Origin POST bootstrap; GET remains available. The browser confirmation uses pre-login proof, so an active owner must explicitly sign out first. See the [account-page guide](../frontend/ACCOUNTS.md).
