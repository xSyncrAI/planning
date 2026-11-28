# PostgreSQL migrations and service roles

Owner analysis migration `app_0014` adds protected owner-origin attestations,
immutable submission receipts and request associations, explicit policy selection,
and atomic case/request publication. Deploy explicitly before the new intake code;
see [analysis setup, bounds and retained-data rollback](../backend/ANALYSIS.md).

Owner correction migration `app_0013` adds immutable revision-link membership and correction provenance/receipts, plus shared batch context generation and narrow owner publication capabilities. See [correction rollout, forward rollback and disposable acceptance](../backend/CORRECTIONS.md#verification-and-rollout). Populated correction history is retained; ordinary rollback uses a forward correction.

Story [006](../tasks/xSyncrAI-006.md) implements the [reviewed 005 model](../docs/architecture/xSyncrAI-PostgreSQL-Data-Model.md). The migration baseline contains 47 application, 2 workflow and 2 restricted evaluation tables, plus three Alembic version tables. Table installation does not implement authentication, intake, reconciliation, reviewer APIs or worker processes.

## Environments and ownership

| History | Location | Migration owner | Revision table |
| --- | --- | --- | --- |
| App | [backend migrations](../backend/migrations/) | `xs_app_owner`, with app-local helper ownership capability | `app.alembic_version` |
| Workflow | [workflow migrations](../agentic-workflow/migrations/) | `xs_workflow_owner` | `workflow.alembic_version` |
| Evaluation | [evaluation migrations](evaluation/migrations/) | `xs_eval_owner` | `evaluation.alembic_version` |

Evaluation is administrative tooling using the backend Python environment, not another service. It installs empty sealed-data tables; 019 still owns dataset generation, storage workflows and held-out isolation. App/workflow migrators cannot access these tables. No migration depends on another service's SQL objects.

Revision-owned SQL assets have their own [source/hash manifest](baseline-manifest.json). They do not read mutable documentation SQL at upgrade time. Change published definitions through new revisions. Each revision also carries a frozen expected catalog, checked before and after migration operations. A future revision must include its reviewed own-schema expectation, derived in an isolated reference environment; do not capture an unexpectedly drifted live database as a way to bless it. The [005 SQL](../docs/architecture/ddl/README.md) remains the independently loaded reference for parity testing.

## One-time explicit local initialization

Use Python 3.13 and the existing service Poetry environments; `make install` in each service installs its locked Alembic, SQLAlchemy and Psycopg dependencies. The backend environment runs administrative commands below from the repository root. Docker PostgreSQL must already be running, and the named target database must exist. These commands are explicit deployment operations, not part of API startup or the test suite.

Create a private target profile without connecting to PostgreSQL:

```bash
backend/.venv/bin/python -m database.manage credentials \
  --host 127.0.0.1 --port 5432 --database xsyncrai \
  --output .env.database-local.json
```

The file is created exclusively with mode 600 and is Git-ignored. It contains separate generated passwords for five runtime capabilities, evaluator tooling and three migrators. Keep it private; do not paste it into messages, command lines or tracked configuration. Existing files/passwords are not overwritten. Existing `.env.postgres` is not changed. The credential-free `.env.database.example` files describe opt-in settings; they are not valid credentials.

Supply `SYNCRAI_DB_ADMIN_URL` through a secure process environment for **the same host, port and database**, using an administrative account authorized for bootstrap. Its value is a Psycopg connection string or PostgreSQL URI; it is deliberately not printed or accepted as a CLI argument. Do not reuse it as a migration or runtime URL. The existing local container's administrative password is in your private `.env.postgres`; this tooling does not read it automatically.

```bash
backend/.venv/bin/python -m database.manage initialize --config .env.database-local.json
```

Initialization validates or creates the non-login owners/capabilities and target-specific login identities. Existing incompatible attributes/memberships fail rather than being silently weakened or accepted. It temporarily grants database CREATE to schema owners, runs each independent Alembic history through its **non-superuser migration login**, and revokes temporary CREATE on both success and failure. Alembic creates the private schemas and version tables. The coordinator reports each reached history; these are separate transactions, not an atomic cross-history release.

The app schema owner has a narrowly scoped membership in non-login `xs_gate` for migration/helper ownership; no runtime reaches either owner. Capabilities remain NOLOGIN. Login memberships explicitly use INHERIT FALSE, SET TRUE, ADMIN FALSE. PUBLIC CONNECT/CREATE is revoked only on the selected project database, with CONNECT granted to its intended logins. Public schema CREATE is also revoked. Ordinary runtime credentials never get DDL or ownership privileges.

On failure, fix the reported target/ownership/credential issue, then rerun the same initialization command/profile. Completed histories remain at their head, transactional failed changes roll back, passwords are preserved and initialization authority is removed. Do not automatically stamp raw-DDL or unknown-ownership databases; use a separately reviewed adoption plan or a fresh disposable database. Credential rotation is a separate administrative operation; repeating bootstrap does not rotate credentials.

## Ordinary upgrades and current versions

After initialization, remove the administrative URL from the process environment used for ordinary work. No administrator is needed for these commands:

```bash
backend/.venv/bin/python -m database.manage current --config .env.database-local.json --history app
backend/.venv/bin/python -m database.manage upgrade --config .env.database-local.json --history app
backend/.venv/bin/python -m database.manage upgrade --config .env.database-local.json --history workflow
backend/.venv/bin/python -m database.manage upgrade --config .env.database-local.json --history evaluation
```

For app/workflow, `make db-current DB_CONFIG=/absolute/private/profile.json` and `make db-upgrade DB_CONFIG=/absolute/private/profile.json` run the fixed service history from its service directory. Each history has a transaction-scoped advisory lock. Ordinary commands refuse missing schemas, incorrect owners and unversioned populated schemas. For direct Alembic use, provide the explicit service-specific `SYNCRAI_APP_MIGRATION_URL`, `SYNCRAI_WORKFLOW_MIGRATION_URL` or `SYNCRAI_EVALUATION_MIGRATION_URL` with the `postgresql+psycopg` dialect and the corresponding INI. The explicit initialization coordinator is required for first schema creation.

Baseline downgrade destroys data and is refused for ordinary targets. Only harness-created disposable targets with a matching database provenance marker can exercise downgrade/re-upgrade. It removes revision-owned objects in dependency order without DROP SCHEMA CASCADE or deleting cluster roles. On an ordinary populated database, use a reviewed forward correction or backup/restore rather than assuming a lossless downgrade.

## Optional runtime connections

Neither FastAPI diagnostic imports database settings or connects/migrates at startup. The per-service `src.database` helper is opt-in: create `DatabaseSettings` with an explicit secret URL and a fixed supported capability, then use `transaction(...)` for one unit of work. Backend supports app/auth/client/sync; workflow supports workflow only. Configuration and errors redact credentials.

Each unit of work assumes its capability using SET LOCAL ROLE before setting transaction-local validated user/organization or upload-session context. Logins without this step have no inherited data access. This is necessary for the client CHECK that tests `current_user=xs_client`: a client cannot insert validated evidence under a different inherited login name. Do not choose capability/context from untrusted browser fields. Services must implement authentication, authority and validated context in their own stories. Commit, rollback and exceptions clear the role/context before pool reuse. Credentials for these capabilities remain separate even if future processes share a container image.

## Verification

From repository root with Docker running:

```bash
backend/.venv/bin/python -m pytest database/tests -q
backend/.venv/bin/ruff check database
backend/.venv/bin/ruff format --check database
backend/.venv/bin/python -m database.verify
```

`make db-check` in either service runs the integrated suite with that service's Python. The explicit suite fails when Docker/dependencies are unavailable; it does not silently skip acceptance. It accepts **no external target**. It creates labeled disposable PostgreSQL 18.6 containers with tmpfs storage, generated passwords and random loopback-only ports, records their exact IDs, and removes only those matching IDs/labels in cleanup. No persistent developer database or volume is reset, migrated or used for fixtures.

The suite compares a separately loaded 005 reference with actual non-superuser migrations; replays the 75 reference SQL and 5 concurrency checks; verifies populated forward/repeat/failure/downgrade paths, initialization cleanup, locks, raw-DDL rejection, and authenticates actual runtime/migrator logins over password-protected TCP. It tests the same transaction helpers used for future connections, cross-schema/evaluation denial, role escalation, client staged-file restrictions and pooled context clearing. Wrong-password rejection establishes that the checks are not trust-authenticated sessions merely bearing a runtime username.

Parity normalization is explicit: three migration metadata tables are excluded from business object/RLS comparisons; necessary app-local helper CREATE is accounted for; `app.context_uuid` changes from provisioning `postgres` ownership to `xs_app_owner` with the identical non-SECURITY-DEFINER body; catalog OIDs, result ordering and ACL grantor identity are not compared. All grantees/privileges/grant options and other object owners/functions/constraints/policies are compared. No general permission or business-rule differences are ignored.

Real service authorization, Mailpit/code delivery and throttling, scanning, reviewer applicability, model access and recovery remain later acceptance work. See the [006 task record](../tasks/xSyncrAI-006.md) for executed results and limitations.

## Compose target

The [local Compose guide](../localdev/README.md) packages these existing operations in an explicit one-shot administrative container. It creates a separate project-owned PostgreSQL volume and private profile; it does not adopt an existing developer database. Ordinary API startup still performs no migration. Use the disposable environment harness for resettable acceptance runs.

## Registration forward revision

The reviewed 005/006 reference remains the immutable 51-table baseline at
`app_0002`. Revision `app_0003` adds restricted registration helpers and one
pre-login CSRF table (52 business/evaluation tables, 55 including three revision
tables at current head). Its SQL/catalog footprint is version-owned under
`backend/migrations/versions/app_0003/`; existing migrations are unchanged.
`database.verify` first checks baseline parity, then current catalog expectations
and the registration forward acceptance suite. Runtime receives EXECUTE grants
only; the non-login helper owner gains necessary INSERT and CSRF row-lock rights.
See [registration maintenance](../backend/REGISTRATION.md). Application rollback
preserves accounts; this revision requires a reviewed forward fix for schema
rollback rather than deleting developer identities.

Owner verification adds `app_0004` after registration, with durable send admission and restricted token lifecycle helpers. See the [verification guide](../backend/VERIFICATION.md) for explicit upgrade/cleanup and disposable acceptance commands.

Owner sessions add app_0005 after verification, with session-bound CSRF and durable login reservations. See [Owner sessions](../backend/SESSIONS.md) for explicit migration, cleanup and disposable verification.

Owner password recovery adds app_0006 with separate durable send/confirmation admission, narrow reset helpers and explicit cleanup. See [recovery guide](../backend/RECOVERY.md) for migration, guarded rollback and disposable acceptance.

## Owner business authorization

Application revision app_0007 adds a narrow xs_app-executable session/membership/role helper and transaction-held authorization locks. Use the [authorization guide](../backend/AUTHORIZATION.md) for separate app capability configuration, explicit upgrades, guarded rollback and concurrency semantics. Run `backend/.venv/bin/python -m database.verify_authorization` from the repository root for disposable prior-head/fresh-head, round-trip migration, role, pool, HTTP and revocation-race checks. It never targets the persistent developer database.

## Owner intake persistence

Application revision `app_0008` adds tenant-scoped intake operations/attempts, nullable submitted ordinals for legacy documents, ordered uniqueness, and an intake-specific owner audit insertion policy. New admissions persist explicit order; legacy records retain unknown order and are not replayed using guesses. No runtime gains schema ownership or access to workflow/evaluation data. Apply through the existing explicit migration command; startup never migrates. See [intake setup and rollback](../backend/INTAKE.md). Verify with `backend/.venv/bin/python -m database.verify_intake` or the aggregate database verifier; both use harness-owned targets only.

## Evidence validation migration (023)

The additive `app_0009` migration introduces organization validation fencing and durable document validation work. Apply it only through the explicit `database.manage upgrade --history app --config ...` procedure above; application startup never migrates. It preserves existing evidence rows and admission/retry identities. Administrators can set `app.organizations.validation_enabled=false` to fence new claims and outcome publication; the application runtime has no direct permission to change this fence.

Rollback begins by disabling and quiescing validation, retaining evidence and metadata. Prefer an additive corrective migration for persistent targets. Downgrade is restricted to harness-owned disposable targets. `backend/.venv/bin/python -m database.verify_validation` checks fresh/populated migration, disposable downgrade/re-upgrade, claims, expiry, retries, fencing and runtime grants. The validator is connected in the 023 draft; acceptance and Linux runtime verification remain pending, as recorded in its task record.

## Structured normalization migration (024)

The `app_0010` revision adds independent document normalization work,
pre-case invoice interpretations, unmapped raw rows, email metadata, source
associations and field references. It preserves the app_0009 evidence/validation
tables and existing source interpretations. Source output is immutable and
tenant-scoped; runtime has no direct write grants to the new tables. The frozen
catalog is derived from the authored SQL on an isolated prior-head database.

Apply through the existing explicit `database.manage upgrade --history app`
command with a selected private profile; startup never migrates. No persistent
target is upgraded by the verification suite. Stop and fence consumers before
administrative schema operations. Prefer a forward fix for retained data;
downgrade is guarded to disposable targets and removes new tables plus only
the source/typed rows explicitly associated with normalization results. Existing
evidence, pre-existing sources and validation rows remain. Foreign keys stay
active, so downstream references refuse and roll back the whole downgrade;
immutable-source triggers and helper grants are restored transactionally.

Run `backend/.venv/bin/python -m database.verify_normalization` from the checkout
root for fresh/populated upgrade, downgrade/re-upgrade, catalog, tenant policy
and evidence-preservation checks. Consumer/adapter and integration acceptance
results are recorded in [024](../tasks/xSyncrAI-024.md).

The claim/descriptor/renew/failure/publication functions execute as
`xs_gate` with fixed search paths and explicit app-capability EXECUTE grants.
Account/client/sync capabilities gain no access. Descriptors require current
admission, successful policy/hash attestation, a live claim and the administrative
validation fence. Runtime has no general output mutation grants. Publication
reads only a plain, non-inherited, non-RLS temporary table with built-in column
types, validates bounds/types/tenant identities and commits all source/typed
output and the result state in one transaction. It rejects caller views or
custom staging types rather than running attacker-defined expressions as gate.
Reset/claim expiry invalidate subsequent publication; prior failed attempts
cannot leave visible partial output. Reader-byte checks remain a separate
consumer obligation before calling publication.

Admission row locking uses column-level `UPDATE(id)` only for the non-login
helper owner, with an UPDATE policy whose `WITH CHECK (false)` forbids actual
mutation. The focused verifier proves both successful fenced publication and
rejected admission updates. Runtime roles gain no admission-update privileges.

### Intake provenance revision app_0011

The explicit app migration adds reference-targeted immutable field provenance and
tenant event lineage. Existing constraints remain in force for legacy producers.
Pause consumers, upgrade explicitly, and run the bounded resumable
`database.provenance_backfill` command with migration credentials before enabling
inspection. See [026 deployment and API guide](../backend/INTAKE.md#intake-audit-and-field-provenance-026).
`backend/.venv/bin/python -m database.verify_provenance` verifies disposable
populated upgrade/adoption/publication and guarded downgrade/re-upgrade. Ordinary
populated rollback uses a forward correction, preserving audit and citations.

### Owner intake finalization revision app_0012

Explicitly upgrade the application history to `app_0012` before deploying the
027 API. This adds immutable tenant-scoped finalization receipts and included /
excluded document membership with restricted publication authority. Existing
evidence and historical ready batches receive no fabricated receipts. Stop
writers/consumers for migration; ordinary API startup never migrates.

`backend/.venv/bin/python -m database.verify_finalization` uses disposable
PostgreSQL to verify populated upgrade, empty downgrade/re-upgrade, tenant and
capability boundaries, atomic publication and concurrency. Populated receipt
downgrade is refused even on disposable targets: retain history and deploy a
forward correction. Originals, provenance and audit remain preserved.

### Durable workflow jobs (045)

Workflow head `wf_0002` adds the three-execution cap, result/state invariants,
bounded attempt observations, worker heartbeat, fenced transient retry and bounded
expired-lease recovery. Claims and renewals use a 60-second lease; retries wait
5 then 15 seconds. Expired jobs are recovered in locked batches before eligible
claims, without retaining a transaction during graph work. Runtime retains SELECT
and controlled function grants only. The immutable `wf_0001` baseline is unchanged.

Run `agentic-workflow/.venv/bin/python -m database.verify_workflow` from the root
for disposable PostgreSQL migration/queue/API/child verification. It accepts no
external target and removes only its label-verified container. It verifies
incompatible legacy attempt-limit rejection, rollback on disposable targets,
concurrent claims/replays, stale fences, backoff/exhaustion and real skeleton
execution. Retained environments should disable the worker for rollback and use
a reviewed forward repair; the migration never silently truncates old budgets.

## Integrated outcome migrations (050)

`app_0017` freezes rejection authority in future snapshots; `app_0018` schedules
recoverable promotion and installs narrow sync claim/renew/fail/promote helpers.
`wf_0003` separates typed business output capacity and worker capability while
preserving skeleton history. Apply upgrades explicitly with the existing service
migration commands. See [application acceptance and recovery](../backend/SYNC.md)
and [snapshot recovery](../backend/ANALYSIS.md#frozen-rejection-authority-050).
The sync role receives no direct case writes or generic import authority.
Published migration SQL/catalogs remain fixed; retained business history requires
forward repair. Disabling activation does not erase snapshots or accepted output.

`backend/.venv/bin/python -m database.verify_business_pipeline` owns disposable
PostgreSQL and real local workflow subprocesses, verifies actual 038/039 hydration,
046–049 execution, atomic promotion, restart recovery, lease/currentness fences and
scoped inspection. It never uses a retained target or a business-result peer.

## Matching advice and reservations (071)

`app_0019` adds immutable, membership-guarded advisory storage and explicit v3
publication/import/promotion support. `wf_0004` adds fenced shared investigation,
call, batch and authorized-run ledgers plus the opt-in matching worker capability.
Runtime roles use narrow functions; they cannot directly mutate ledgers/advice.
Apply migrations explicitly before enabling live publication. Disable publication
for rollback and preserve existing audit/reservations. See
[workflow recovery](../agentic-workflow/PIPELINE.md#live-matching-integration-071-in-progress).
Disposable checks: `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_matching`
and `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_matching_publication`.

`wf_0005` expands matching ledger ceilings additively to eight ordinal slots and
24 batch requests. Its replacement reservation function enforces the request's
frozen execution ceiling (capped at 24). Old frozen six-call profiles retain six.
History-preserving downgrade safeguards remain; disposable rollback/re-upgrade
and expanded reservation boundaries are checked by `database.verify_matching`.

Expanded matching also requires **app_0020**: its result-admission function
honors the frozen batch/execution ceiling (at most 24) instead of the old six.
Real 14-request output is verified by zero-provider-call replay using
`PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_matching_expanded`.
The expanded live run remains failed acceptance due to a model citation typo;
no evidence/authority validation is weakened. See the 071 task/evidence status.

`app_0021` admits the explicitly frozen matching prompt version rather than a
hard-coded v1 literal. New v2 jobs require compatible 13.0.0 consumers; old v1
jobs keep their original decoding and limits. Prompt identity is still selected
by the server and bound into the immutable configuration fingerprint.

## Scoped owner decisions (040)

Application head app_0028 adds immutable decision receipts, request-more targets and semantic resolution bases, with restricted owner publication and retained-resolution evaluation during result acceptance. Apply explicitly before deploying the decision API; startup never migrates. Retained history requires forward repair; populated receipts prevent downgrade. See [deployment and verification](../backend/DECISIONS.md). `backend/.venv/bin/python -m database.verify_decisions` uses only harness-owned PostgreSQL and local workflow processes to verify migration, authorization, atomicity, retry, outcome and rerun behavior.


Application head app_0029 adds immutable run acceptance applicability observations and narrowly authorized history read helpers. It preserves app_0028 decision semantics and records new acceptance observations atomically with the canonical acceptance event; absent legacy proof remains unknown. Schema deployment is explicit, startup never migrates, and populated run history requires forward repair. See [history API/deployment](../backend/CASES.md#revision-and-run-history-041) and `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_history` for disposable migration, tenant/role and real workflow acceptance.

## Durable stage progress (074)

Explicit revisions `app_0030` and `wf_0008` add bounded application projections and
workflow per-attempt stage snapshots. Deploy compatible readers/writers before
using the carousel; ordinary startup never migrates. Existing frozen envelopes,
results and skeleton status are unchanged. The separate `stage-observation-v1`
endpoint negotiates stage support; 404 means no stage snapshot is available.
Legacy execution totals remain useful without invented stage detail. Roll back
readers/writers independently and retain these additive tables; downgrade refuses
to discard progress history. Catalog expectations were captured in an isolated
reference database.

Run `backend/.venv/bin/python -m database.verify_progress` from the checkout root
for harness-owned migration, role, lease/lock-wait, sequencing and scoped API
acceptance. It accepts no external reset target and makes no paid provider calls.

## Evaluation aggregate publication (059)

Explicit bootstrap adds the dedicated NOLOGIN `xs_eval_publisher` capability, reachable only through evaluator tooling, followed by application migration `app_0031`. Runtime logins receive SELECT-only RLS-scoped public aggregate reads and retain no restricted-label access. Existing private profiles remain valid. Follow the [publication deployment/rollback guide](../backend/examples/evaluation/README.md); ordinary upgrade requires the preceding explicit bootstrap and never creates roles. Run `PYTHONPATH=backend:. backend/.venv/bin/python -m database.verify_evaluation_publication` against disposable resources to verify migration, retries, privilege denial and authorized API behavior.
