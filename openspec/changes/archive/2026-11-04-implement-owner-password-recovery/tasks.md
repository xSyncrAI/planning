# Tasks

## 1. Restricted recovery persistence

- [x] 1.1 Add app_0006 recovery send/confirmation admission storage, narrow grants and catalog expectations; verify fresh/populated app_0005 upgrades and guarded downgrade/re-upgrade preserve credentials, memberships and existing sessions, and document explicit migration/rollback in a recovery guide.
- [x] 1.2 Implement atomic recovery issuance/replacement and separate durable cooldown/email/IP send limits; verify normalized identity, unknown/disabled/pending eligibility, parallel admission, 59/60-second and hourly boundaries, restart persistence and verification-purpose isolation on independent restricted connections.
- [x] 1.3 Implement durable token-digest/IP confirmation reservations and bounded recovery cleanup; verify ten-slot concurrent caps, unknown-token parity, Retry-After bounds, abandoned/expired finalization and cleanup preserving live/verification records; document conservative reservations and proxy trust.
- [x] 1.4 Implement atomic password replacement, synchronized credential versions, reset-token consumption and all-owner-session revocation; verify rollback injection, double consume, reset/resend/login/logout races, unchanged profile/verification/memberships and real-role isolation without raw passwords in PostgreSQL.

## 2. Recovery API and Mailpit delivery

- [x] 2.1 Add recovery request/confirm schemas and browser validation for pre-login and current-owner proof, preserving existing auth endpoints; verify exact Origin/transport, cookie ambiguity, no downgrade from wrong live owner proof, safe input errors/body bounds and no mutation on rejected requests in focused API tests.
- [x] 2.2 Add recovery-specific Mailpit delivery after committed issuance and generic request orchestration; verify configured-origin fragment links, static secret-free errors, missing configuration, SMTP failure/resend recovery and no session/credential changes on issuance; document API/email usage.
- [x] 2.3 Implement confirmation admission, existing exact-input/blocklist/Argon2id provisioning outside transactions and atomic finalization; verify password boundaries/spaces, blocked/unavailable assets, invalid/wrong-purpose/replayed/expired tokens, capacity failures and no consumption on password rejection in focused tests.
- [x] 2.4 Clear the initiating owner cookie after successful reset and enforce fresh bootstrap/login; verify multiple prior cookies/proofs and the old password fail while the new password works, including pending/disabled states; document the 052 fragment-removal/explicit-submit handoff and mock/API password difference.

## 3. Contracts and operational integration

- [x] 3.1 Generate additive HTTP candidate 2.2.0 and consumer copies using existing publishing/review conventions; verify compatibility, safe error/status/header examples and historical release immutability with `backend/.venv/bin/python scripts/contracts.py check`.
- [x] 3.2 Wire recovery cleanup and database acceptance into documented tooling, update owning account/API/setup links and the stale mock-screen description; verify documented commands against isolated targets, local links and registration/verification/session regression suites without startup migrations.

## 4. Integrated acceptance and review evidence

- [x] 4.1 Add/run an isolated Compose recovery verifier with actual Mailpit mail and two independent cookie sessions; verify request/confirm, all-session revocation, fresh login, signed-in/out CSRF contexts, expiry/replacement/replay, admission/restart persistence, SMTP/database outages and secret-free API/proxy/workflow logs, then remove only verifier-owned resources.
- [x] 4.2 Run backend checks, aggregate HTTP contracts, database migration/acceptance and relevant workflow/frontend consumer checks; record results and any known historical demo-guard limitation, verify scoped story/task/index consistency with generated backlog/OpenSpec/link/diff checks, and leave browser UI acceptance with 052.

## Workflow follow-up

- Review implementation evidence before requesting sync/archive. No automatic archive, commit or push.
