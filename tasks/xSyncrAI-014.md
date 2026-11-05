# xSyncrAI-014 — Implement local password recovery

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-011, xSyncrAI-012 — both Done |
| OpenSpec change | [implement-owner-password-recovery](../openspec/changes/archive/2026-11-04-implement-owner-password-recovery/proposal.md) |

## Delivered behavior and scope

Implements the [014 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-014--implement-local-password-recovery) with generic recovery requests, real Mailpit fragment links, digest-only single-use 30-minute tokens, resend replacement and durable send/confirmation admission. Confirmation atomically changes the password, advances both credential versions and revokes all owner sessions; fresh login is required. Pre-login and current-owner CSRF contexts are supported without fallback from a wrong live-owner proof. Pending owners remain unverified.

The [design](../openspec/changes/archive/2026-11-04-implement-owner-password-recovery/design.md), [delta](../openspec/changes/archive/2026-11-04-implement-owner-password-recovery/specs/owner-account-policy/spec.md) and [checklist](../openspec/changes/archive/2026-11-04-implement-owner-password-recovery/tasks.md) own detail. The [recovery guide](../backend/RECOVERY.md) owns API usage, app_0006 migration, cleanup, proxy trust, rollback and 052 handoff. Immutable HTTP candidate 2.2.0 and consumer copies were generated through the existing publisher; CURRENT tracks the candidate, whose manifest remains candidate pending review. Historical migrations/releases were preserved.

The [mock walkthrough](../mocks/README.md#owner-login-and-account-preview) informs browser recovery; its five-character minimum remains preview-only, while real recovery retains 15–128 characters. Account pages/actual fragment removal remain 052, the authenticated shell 051, and organization-route enforcement 013. No UI completion is claimed.

## Verification — November 4, 2026

- Backend `.venv/bin/poetry run make check`: formatting/lint, 197 tests and live contract checks passed.
- Workflow `.venv/bin/poetry run make check`: formatting/lint, 65 tests and independent contract checks passed.
- Frontend Node 24 `npm run check`: typecheck/lint, 28 tests and one consumer-drift test passed.
- `backend/.venv/bin/python scripts/contracts.py check`: aggregate exporter/release/consumer provenance and compatibility checks passed for candidate 2.2.0.
- `backend/.venv/bin/python -m database.verify_recovery`: populated app_0005 upgrade, fresh-to-head, guarded downgrade/re-upgrade and catalog parity passed. Existing credentials/sessions survive upgrade; rollback preserves changed credentials and revocations and retires outstanding reset links. Focused lifecycle/expiry/replacement/replay, pending/disabled identities, atomic rollback, restricted-role isolation and bounded cleanup passed.
- `backend/.venv/bin/python -m database.verify`: 48 acceptance groups passed on disposable PostgreSQL 18.6. Includes prior registration/verification/session regressions, recovery concurrent email/IP/token caps, cooldown/hourly/15-minute boundaries, independent-store persistence and reset/resend/login/logout races. Raw passwords never enter PostgreSQL.
- `backend/.venv/bin/python scripts/verify_owner_recovery.py`: actual Mailpit and proxy HTTP passed for owner/pre-login proof, replacement/expiry/wrong-purpose/replay, password rejection without token consumption, multiple-session revocation, old-password rejection/new-password fresh login, SMTP/database outages, API/database restarts, durable limits, spoof rejection and secret-free API/proxy/workflow logs. All verifier-owned resources were removed; persistent developer data was not used.
- `backend/.venv/bin/python -m pytest localdev/tests database/tests -q`: 329 passed; one known historical guard failed because it compares backend/database files to fixed commit 3a9362b and rejects later authorized implementations. The unrelated `test_compose_file_and_dockerfile_are_unchanged_by_the_demo` guard was preserved.

Initial Docker Desktop admin/secret-bind creation attempts stalled and were cleaned up. Final Compose acceptance uses the existing host administrative helpers and a private temporary Compose copy without secret bind mounts: PostgreSQL gets its generated disposable environment password, and runtime API receives only its restricted auth profile as a root-owned file. Production Compose/read-only secret configuration is unchanged; that mount mechanism was not revalidated in this environment. The verifier bounds Docker command waits.

Strict OpenSpec, generated backlog, local link/anchor, scoped whitespace, historical artifact immutability and story-scope checks passed. Browser account review remains 052; shared local proxy IP budgets, conservative 15-minute unresolved attempts and nonuniform end-to-end mail timing are documented. The user authorized archival after the review handoff. No commit or push occurred.

## Archive — 2026-11-04

The user selected sync then archive. All four artifacts and 12/12 CLI-tracked tasks were complete. Archived as [2026-11-04-implement-owner-password-recovery](../openspec/changes/archive/2026-11-04-implement-owner-password-recovery/proposal.md). Eight recovery requirements were merged into the [maintained owner policy](../openspec/specs/owner-account-policy/spec.md), preserving its Purpose and existing 25 requirements. Post-sync comparison confirmed every delta requirement is present; strict validation passed for the change and all 21 maintained specs. Story 014 is Done. The historical demo-scope test failure, Docker verifier workaround and deferred 052 browser review remain documented above. HTTP candidate 2.2.0 keeps its immutable candidate manifest. No commit or push occurred.
