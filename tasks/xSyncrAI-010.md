# xSyncrAI-010 — Implement owner registration and organization creation

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-006, xSyncrAI-009 — both Done |
| OpenSpec change | [implement-owner-registration](../openspec/changes/archive/2026-11-01-implement-owner-registration/proposal.md) |

## Delivered behavior

Implements the [010 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-010--implement-owner-registration-and-organization-creation) under the [adopted owner policy](../docs/architecture/xSyncrAI-Accounts-and-Intake.md#owner-accounts). Registration atomically persists an unverified user, Argon2id password credential, initial organization and owner membership through restricted database helpers. Normalized duplicates receive neutral acceptance without mutation. Pre-login CSRF, exact Origin/transport guards, offline password blocklist, bounded hashing and secret-safe errors are live. [Setup and maintenance](../backend/REGISTRATION.md) own runtime details, blocklist provenance and hash benchmarks.

[Design](../openspec/changes/archive/2026-11-01-implement-owner-registration/design.md), [requirements](../openspec/changes/archive/2026-11-01-implement-owner-registration/specs/owner-account-policy/spec.md) and [checklist](../openspec/changes/archive/2026-11-01-implement-owner-registration/tasks.md) own the plan and detailed scenarios. HTTP candidate release 1.1.0 is additive; prior releases and historical migrations remain unchanged. Verification email, owner sessions and account pages remain 011/012/052; the mock has no signup screen, as already assigned to 052.

## Verification — November 1, 2026

- Backend `.venv/bin/poetry run make check`: formatting/lint, 138 tests and live contract checks passed.
- Workflow `.venv/bin/poetry run make check`: 63 tests, formatting/lint and independent contracts passed.
- Frontend `PATH=/opt/homebrew/opt/node@24/bin:$PATH npm run check`: typecheck/lint, 28 Vitest tests and one consumer-drift test passed.
- `backend/.venv/bin/python scripts/contracts.py check`: aggregate release/export/consumer checks passed; candidate 1.1.0 remains subject to review.
- `backend/.venv/bin/python -m pytest localdev/tests database/tests -q`: 17 tests passed.
- `backend/.venv/bin/python -m database.verify`: 32 acceptance groups passed on disposable PostgreSQL 18.6, including 75 baseline rollback assertions and five baseline concurrency cases, current catalog, real-login denial, four-record rollback, concurrent duplicates, Unicode normalization, unverified-member denial and persisted CSRF expiry/replacement.
- `backend/.venv/bin/python scripts/verify_registration.py`: clean container builds and real same-origin proxy HTTP passed for two accounts, case/whitespace duplicate races, injected partial failure, API/DB restart persistence and database-outage-safe diagnostics. Read-only auth-only mount verified. Harness resources removed; persistent developer data was not used.
- Hash benchmark: 20 hashes at concurrency two on macOS arm64, median 63.60 ms, p95 78.48 ms, peak process RSS 155.8 MiB; explicit parameters and finite blocklist coverage are documented in the backend guide.
- Strict OpenSpec, backlog rendering, 109 local links/anchors, scoped backlog comparison, historical migration/release immutability and whitespace checks passed.

Limitations: account UI and hosted TLS deployment are outside 010; hash timings are local hardware measurements and the bundled blocklist has finite coverage. The user requested archival after clarifying the delivered API scope, then explicitly selected specification sync on November 1, 2026. Archived as `2026-11-01-implement-owner-registration` with 14/14 tasks complete. All five registration requirements were synced into the maintained [owner policy](../openspec/specs/owner-account-policy/spec.md), preserving its original seven requirements and Purpose. Strict validation passed for the change before archival and all 13 maintained specs. Archive links, active inventory and backlog consistency were verified. No commit or push occurred; downstream account stories require their own requests.
