# xSyncrAI-012 — Implement owner login, logout, and sessions

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-010, xSyncrAI-011 — both Done |
| OpenSpec change | [implement-owner-sessions](../openspec/changes/archive/2026-11-04-implement-owner-sessions/proposal.md) |

## Delivered behavior and scope

Implements the [012 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-012--implement-owner-login-logout-and-sessions): protected cookie login/logout/me, digest-only revocable eight-hour sessions, session-bound CSRF rotation/reload recovery, current user/credential/membership checks and durable concurrent email/IP login limits. Argon2 verification runs outside database transactions with bounded capacity and unknown-user dummy verification. app_0005 adds restricted session helpers and login reservations; connection checkout now detects stale connections after database restart.

The [design](../openspec/changes/archive/2026-11-04-implement-owner-sessions/design.md), [spec delta](../openspec/changes/archive/2026-11-04-implement-owner-sessions/specs/owner-account-policy/spec.md) and [checklist](../openspec/changes/archive/2026-11-04-implement-owner-sessions/tasks.md) own details. [Session guide](../backend/SESSIONS.md) owns API usage, migration, cleanup, conservative attempt reservations, proxy trust and rollback. HTTP candidate 2.1.0 and consumer copies were generated with the existing publisher, which advances CURRENT to the candidate; manifest state remains candidate pending review. Historical migrations/releases were preserved.

Record/file route coverage remains 013, recovery 014, and browser shell/account pages 051/052. The mock has workspace/client flows but no owner login screens; that UI-reference gap remains 052. HTTP verification here does not claim browser page acceptance.

## Verification — November 4, 2026

- Backend `.venv/bin/poetry run make check`: format/lint, 190 tests and application contract checks passed.
- Workflow `.venv/bin/poetry run make check`: format/lint, 65 tests and independent contract checks passed.
- Frontend Node 24 `npm run check`: typecheck/lint, 28 tests and consumer-drift test passed.
- `backend/.venv/bin/python scripts/contracts.py check`: aggregate compatibility/export/consumer provenance passed for candidate 2.1.0.
- `backend/.venv/bin/python -m database.verify`: 42 acceptance groups passed, including existing migration/registration/verification regressions and new session isolation/concurrency/lifecycle checks on PostgreSQL 18.6. A subsequent focused session run added issuance rollback and expired pre-login coverage.
- `backend/.venv/bin/python -m database.verify_sessions`: fresh/head, app_0004 upgrade, legacy-session revocation, guarded downgrade/re-upgrade and catalog parity passed. Includes independent-store ten-slot caps, rolling-window expiry/cleanup, success release, one-use contexts, credential/account/membership fences, atomic rollback and real restricted-role denial.
- `backend/.venv/bin/python scripts/verify_owner_sessions.py`: isolated Compose verification passed through the real UI proxy with real Mailpit verification, protected cookies, CSRF rotation, independent sessions, logout replay, API/DB restart persistence, expiry/version/membership fences, durable throttles, forwarded-header spoof rejection, safe outages and secret-free API/proxy/workflow logs. The first run exposed a stale pooled connection after PostgreSQL restart; pool pre-ping fixed it and the rerun passed. Verifier-owned resources were removed; persistent developer data was not used.
- `backend/.venv/bin/python -m pytest localdev/tests database/tests -q`: 329 passed, one historical guard failed. `test_compose_file_and_dockerfile_are_unchanged_by_the_demo` compares all backend source/migrations/database paths against commit `3a9362b`, so it rejects this authorized session implementation. That earlier demo-only scope guard was left unchanged. Initial sandbox process-identity failures disappeared when rerun with process-inspection access.

Strict OpenSpec, generated backlog, 151 local links/anchors, historical artifact immutability and scoped whitespace checks passed. All session acceptance is automated; manual owner account page review awaits 052. Latest CSRF proof wins across tabs; default local proxy IP shares a throttle bucket; conservative unresolved attempts remain counted for 15 minutes. No constant end-to-end login timing guarantee is asserted. The user authorized archival after the recorded review handoff. No commit or push occurred.

## Archive — 2026-11-04

User selected sync then archive. All four artifacts and 12/12 CLI-tracked implementation tasks were complete. Archived as [2026-11-04-implement-owner-sessions](../openspec/changes/archive/2026-11-04-implement-owner-sessions/proposal.md). Seven session requirements were merged into the [maintained owner policy](../openspec/specs/owner-account-policy/spec.md), preserving its Purpose and existing 18 requirements; post-sync comparison confirmed no remaining delta. Strict validation passed for the change and all 21 maintained specs. Story 012 is Done; the historical demo-scope guard failure and deferred 052 browser review remain documented above. HTTP release 2.1.0 retains its immutable candidate manifest. No commit or push occurred.
