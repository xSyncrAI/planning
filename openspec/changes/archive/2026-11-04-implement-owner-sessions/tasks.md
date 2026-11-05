# Tasks

## 1. Durable session and login persistence

- [x] 1.1 Add app_0005 login-attempt/proof storage, explicit legacy-session revocation and narrow RLS/security-definer grants; verify fresh/app_0004 upgrades, catalog parity and guarded downgrade/re-upgrade using disposable databases and document migration/rollback commands.
- [x] 1.2 Implement atomic email/IP reservation admission, one-use finalization and bounded cleanup; verify ten-slot concurrent admission, successful release, failed/abandoned persistence, restart behavior, 15-minute boundary and Retry-After calculations in database acceptance tests; document conservative reservation behavior.
- [x] 1.3 Implement credential snapshot lookup, version/state-fenced issuance, current identity/membership lookup, proof rotation and logout helpers; verify stale credential/disabled/unverified rejection, consumed pre-login races, fixed expiry, revoked memberships, independent sessions and real restricted-role privilege denial.

## 2. Password and API session behavior

- [x] 2.1 Extend bounded Argon2id verification with dummy unknown-user work and safe capacity/hash-error handling; verify exact whitespace/Unicode input, generic credential errors and no transaction held during hashing with focused password/store tests.
- [x] 2.2 Add login request/response/error contracts and orchestration over the three transaction stages; verify input bounds, Origin/CSRF-before-mutation, pending-account disclosure only with correct credentials, disabled/unknown/wrong-password parity, interrupted finalization and no cookie before commit in API tests.
- [x] 2.3 Add strict owner-cookie parsing and reusable identity/organization checks plus me; verify cookie flags/local-profile rejection, duplicate cookies, expired/revoked/outdated sessions, empty/current memberships and owner/upload/pre-login separation in API tests.
- [x] 2.4 Extend CSRF bootstrap for session-bound proof and implement current-session logout; verify proof rotation/reload recovery, cross-session rejection, cookie clearing, independent-session survival and 503 revocation failure semantics; document frontend memory-only proof and logout-before-account-switch integration in the backend account guide.

## 3. HTTP and operational integration

- [x] 3.1 Export additive candidate 2.1.0 against current 2.0.0 with cookie security, CSRF, safe errors, Retry-After and me examples; verify compatibility, immutable prior releases and required consumer/export checks using `backend/.venv/bin/python scripts/contracts.py check`, following existing release-review rules.
- [x] 3.2 Extend explicit cleanup/verification commands and owning account/HTTP documentation for delivered sessions, login limits, proxy trust and rollback; verify documented commands against isolated targets and local links, keeping 013/014/051/052 handoffs explicit.

## 4. Acceptance integration and review evidence

- [x] 4.1 Add an isolated Compose HTTP verifier with synthetic verified owners and real proxy/cookies; verify login/me/logout, restart persistence, cross-process limits, controlled expiry/version/revocation, CSRF/Origin/transport failures, real-role isolation, dependency outages and secret-free API/proxy/workflow logs; retain concise evidence and remove only verifier-owned resources.
- [x] 4.2 Run backend checks, aggregate contracts, database acceptance/migration suites and relevant workflow/frontend consumer regressions; verify health/demo remain database-independent and no startup migrations or historical release/migration edits occurred, recording any limitations.
- [x] 4.3 Record acceptance evidence and align only story 012 task/index/backlog status; verify `python3 scripts/render_backlog.py --check`, strict OpenSpec validation, local links and scoped diff checks; leave UI and full record-route authorization acceptance with their owning stories.

## Workflow follow-up

- Obtain user review before archival or contract promotion requiring review. Sync/archive only when separately requested; no automatic commit or push.
