# xSyncrAI-006 verification evidence

Executed 2026-10-29T19:56:45-04:00. Review readiness only; no persistent developer database was initialized.

## Environment and commands

- Python 3.13; PostgreSQL 18.6. Locked packages: {"alembic": "1.20.1", "SQLAlchemy": "2.1.6", "psycopg": "3.3.6"}.
- Backend: `.venv/bin/poetry run make check` — 60 tests passed plus Ruff formatting/lint.
- Workflow: `.venv/bin/poetry run make check` — 53 tests passed plus Ruff formatting/lint.
- Root tooling: `backend/.venv/bin/python -m pytest database/tests -q` — 7 tests passed.
- Integration: `.venv/bin/poetry run make db-check` from backend — 25 integration groups passed, including the 75 reference SQL assertions and 5 reference concurrency checks.
- Real PostgreSQL password authentication was exercised for every runtime capability and all three migrators; a deliberately wrong password was rejected.

## Integration results

- fresh initialization through separate non-superuser migration logins
- 51 reviewed tables plus 3 independent revision tables; full catalog parity
- 005 rollback suite: 75 checks against migrated definitions
- 005 concurrency suite: 5 checks with target/provenance adapter only
- baseline downgrade refuses missing disposable provenance
- populated core-to-access forward upgrade preserves data and other histories
- disposable baseline downgrade/re-upgrade reconstructs application
- repeat bootstrap/head preserves credential verifiers and objects
- initialization failure/retry revokes every temporary schema-create grant
- bootstrap rejects unexpected capability membership before mutation
- failed revision rolls back object/history and releases migration lock
- wrong ownership and unversioned raw-DDL schemas are never auto-stamped
- versioned baseline catalog drift rejects upgrade-to-head
- documented service Make current/upgrade commands work without admin
- actual migration login serializes on per-history lock and resumes
- post-upgrade catalog remains identical to reviewed baseline
- app: password login, capability/tenant isolation, escalation denial and pool reset
- auth: password login, capability/tenant isolation, escalation denial and pool reset
- client: password login, capability/tenant isolation, escalation denial and pool reset
- sync: password login, capability/tenant isolation, escalation denial and pool reset
- workflow: password login, capability/tenant isolation, escalation denial and pool reset
- app: non-superuser migrator restricted to own schema
- workflow: non-superuser migrator restricted to own schema
- evaluation: non-superuser migrator restricted to own schema
- incorrect runtime password rejected by PostgreSQL authentication

## Parity and target safety

Baseline: 51 reviewed tables and their columns/domains/constraints/indexes/triggers/functions/policies/ACLs, plus 3 separately counted Alembic revision tables. Per-revision catalog snapshots also detect drift during ordinary upgrades. [Baseline manifest](baseline-manifest.json) records reference source hashes and immutable upgrade/downgrade/catalog assets.

Explicit normalization: OIDs/order/ACL grantor identity; migration metadata; app-local helper CREATE; provisioning ownership of non-SECURITY-DEFINER `app.context_uuid` becomes `xs_app_owner`, preserving its exact body. No other function body, object owner, grantee/privilege/grant option, constraint or policy difference is accepted. The 005 SQL suite excludes only Alembic metadata from its blanket business-table RLS assertion. The old concurrency harness is adapted only to this run’s recorded container ID and named database.

The suite creates two generated-password, random-loopback-port, tmpfs clusters and removes only exact matching IDs/run labels. Main SQL fixtures roll back; committed concurrent/upgrade fixtures disappear with disposable storage. Actual initialization failure and a failing SQL revision verified cleanup/rollback. No external target is accepted by verification.

Cleanup confirmed: no `xsyncrai-006-test-` containers remain, including the earlier harness instance. The existing `xsyncrai-postgres` container remains healthy; a read-only query returned zero app/workflow/evaluation schemas in its `xsyncrai` database.

## Limits

No real registration/intake/reviewer endpoints, provider secrets, policy decisions, file scanning, sealed labels or durable worker execution were introduced. Optional connection helpers are not wired to diagnostic startup. Evaluation tooling/data workflows remain 019; full local orchestration remains 007. The app schema deliberately preserves existing capability gaps for later service stories rather than broadening grants.

User review is pending. No archive, commit or push occurred.

## Structured normalization verification (024)

The current aggregate suite includes 024 authority/publication acceptance and
reports 61 groups with 66 current business tables. Run
`backend/.venv/bin/python -m database.verify_normalization` separately for
fresh/populated app_0009-to-app_0010 migration, byte-for-byte legacy preservation,
normalization-populated downgrade/re-upgrade, wrong-provenance refusal and
atomic refusal when a downstream case references a generated source.

The focused suite also exercises narrow grants/RLS, claim races, expiry,
organization fences, publication rollback/idempotency, every typed adapter,
unmapped raw rows, source references and bounded client I/O/pool recovery.
Verification accepts no persistent target. Real scanner/Compose and service
results are maintained in [024](../tasks/xSyncrAI-024.md); this supplements the
earlier 006 baseline record above.
