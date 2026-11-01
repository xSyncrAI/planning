# xSyncrAI-011 — Verify owner email through the local inbox

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-007, xSyncrAI-010 — both Done |
| OpenSpec change | [implement-owner-email-verification](../openspec/changes/archive/2026-11-01-implement-owner-email-verification/proposal.md) |

## Delivered behavior and scope

Implements the [011 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-011--verify-owner-email-through-the-local-inbox) for API/email under the adopted [account policy](../docs/architecture/xSyncrAI-Accounts-and-Intake.md). Request/resend sends real Mailpit links with digest-only, 24-hour, single-use verification tokens, atomic replacement/confirmation and durable email/IP limits. Existing pre-login CSRF/Origin/transport protections apply. Registration remains separate; SMTP failure leaves recoverable pending accounts and resend support. No automatic login or new authority is issued.

The [design](../openspec/changes/archive/2026-11-01-implement-owner-email-verification/design.md), [spec delta](../openspec/changes/archive/2026-11-01-implement-owner-email-verification/specs/owner-account-policy/spec.md) and [checklist](../openspec/changes/archive/2026-11-01-implement-owner-email-verification/tasks.md) own details. [Backend guide](../backend/VERIFICATION.md) owns setup, API usage, proxy trust, explicit migration/cleanup and recovery. Additive migration app_0004 and HTTP candidate 1.2.0 preserve historical migrations/releases.

User confirmed API/email-only scope on November 1, 2026. All verification browser work remains explicitly captured in [052](xSyncrAI-052.md) and its backlog acceptance note. Clicking /verify-email does not yet complete the browser flow. Current storage denies unverified organization authority; actual session/client-request HTTP enforcement remains downstream.

## Verification — November 1, 2026

- Backend `.venv/bin/poetry run make check`: formatting/lint, 145 tests and live contract checks passed.
- Workflow `.venv/bin/poetry run make check`: formatting/lint, 63 tests and independent contracts passed.
- Frontend `PATH=/opt/homebrew/opt/node@24/bin:$PATH npm run check`: typecheck/lint, 28 tests and one consumer-drift test passed.
- `backend/.venv/bin/python scripts/contracts.py check`: aggregate release/export/consumer checks passed; candidate 1.2.0 awaits review.
- `backend/.venv/bin/python -m pytest localdev/tests database/tests -q`: 17 tests passed.
- `backend/.venv/bin/python -m database.verify`: 38 acceptance groups passed on disposable PostgreSQL 18.6, including baseline rollback/concurrency, restricted real logins, registration regression and verification lifecycle/limits/rollback/concurrency/cleanup.
- `backend/.venv/bin/python -m database.verify_verification`: fresh-to-head, app_0003 upgrade, guarded downgrade/re-upgrade and catalog parity passed; lifecycle, shared-IP concurrency, 59/60-second cooldown boundary, rolling-hour limits and independent-store persistence passed.
- `backend/.venv/bin/python scripts/verify_owner_verification.py`: clean builds and actual Mailpit/proxy HTTP passed for generated fragment links, CSRF, replacement/expiry/wrong-purpose/replay, SMTP failure/resend recovery, API/DB restart persistence, no owner session, read-only auth-only mount, secret-free API/workflow logs and DB-independent diagnostics. Initial Compose preparation attempts stalled and were cleaned up; final noninteractive run with visible preparation diagnostics passed and removed its own containers/volumes. Persistent developer data was not used.

Strict OpenSpec, backlog consistency, 138 local links/anchors, historical migration/release immutability and scoped tracking/whitespace checks passed. All 13 implementation tasks are complete. Host launcher also disables automatic proxy-header rewriting; custom Uvicorn commands must do the same. Default Compose intentionally shares the frontend proxy IP throttle bucket; hosted trusted forwarding is separately configurable. Delivery has no automatic retry or constant-time SMTP timing guarantee. The user accepted API/email-only scope based on the recorded automated evidence and requested archival; manual end-to-end browser review is deferred until 012 and 052 are complete. No commit or push occurred.

## Archive — November 1, 2026

Archived as `2026-11-01-implement-owner-email-verification` after explicit user selection to sync then archive. All four artifacts and 13/13 implementation tasks were complete. Six added verification requirements were merged into the maintained [owner policy](../openspec/specs/owner-account-policy/spec.md), preserving its existing 12 requirements and Purpose; strict validation passed for the change and all 13 maintained specs. API/email delivery is Done; deferred manual browser testing does not assert completion of 012 or 052.
