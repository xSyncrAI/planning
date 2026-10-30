# xSyncrAI-006 — Create database migrations and service roles

| Field | Value |
| --- | --- |
| Status | Done |
| Phase / scope | Phase 1 / MVP 1 core |
| Owner | Unassigned |
| Dependencies | xSyncrAI-001, xSyncrAI-003, xSyncrAI-005 — all Done |
| OpenSpec change | [`create-postgresql-migrations-and-roles`](../openspec/changes/archive/2026-10-29-create-postgresql-migrations-and-roles/proposal.md) (archived) |

## Delivered behavior

Implemented [backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-006--create-database-migrations-and-service-roles) against the [reviewed 005 baseline](xSyncrAI-005.md): independent app/workflow migrations and a restricted administrative evaluation history, explicit role/login bootstrap, and optional transaction helpers. All 51 reviewed tables are versioned, alongside three independent Alembic revision tables. Diagnostic service startup remains database-free.

The [design](../openspec/changes/archive/2026-10-29-create-postgresql-migrations-and-roles/design.md), [lifecycle spec](../openspec/changes/archive/2026-10-29-create-postgresql-migrations-and-roles/specs/database-lifecycle/spec.md) and [implementation checklist](../openspec/changes/archive/2026-10-29-create-postgresql-migrations-and-roles/tasks.md) own the detailed contracts and progress. [Database setup](../database/README.md) documents initialization, ordinary upgrades, retry and disposable-only baseline rollback. Immutable revision assets and per-revision catalog checks reject unexpected drift or unversioned raw-DDL auto-stamping.

## Verification

Executed October 29, 2026; full results and narrowly enumerated parity normalizations are in [verification evidence](../database/VERIFICATION.md).

- Backend and workflow: `.venv/bin/poetry run make check` in each service — 60 and 53 tests passed respectively, plus Ruff formatting/lint.
- Root: `backend/.venv/bin/python -m pytest database/tests -q` — 7 tests passed.
- Backend: `.venv/bin/poetry run make db-check` — 25 integration groups passed, including all 75 baseline SQL assertions and 5 concurrency checks. Real password-authenticated runtime and migration logins verified allowed operations, isolation, escalation denial and pooled context cleanup.
- Full catalog parity, populated forward upgrade preserving a reviewer decision, failing revision rollback, independent histories/locking, repeated bootstrap/head, drift refusal and initialization failure/retry passed.
- Strict change/all OpenSpec validation, generated backlog consistency and local documentation link/whitespace checks passed.
- Disposable test containers and the earlier harness instance were removed. Read-only inspection confirmed the existing healthy `xsyncrai-postgres` database still has zero app/workflow/evaluation schemas; no persistent deployment occurred.

## Review and boundaries

User review and archival were authorized October 29, 2026. All 14 implementation tasks are complete. The database-lifecycle specification was synced into [maintained specs](../openspec/specs/database-lifecycle/spec.md) and verified against every delta requirement before archival. Strict spec validation passed (9 specs); post-archive all-item validation passed (10 items), backlog consistency and repaired archive-relative links/whitespace checks passed. No commit or push occurred. Persistent initialization is a separate explicitly targeted operation. Orchestration remains 007, account policy remains 009, evaluation data remains 019 and later business services remain separate. No 016 owner alignment is asserted.

Planning validation was completed before apply; the implementation results above supersede the proposal's pending checks.
