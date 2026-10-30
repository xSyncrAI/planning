# Tasks

## 1. Dependencies, configuration and administrative bootstrap

- [x] 1.1 Add compatible locked Alembic, SQLAlchemy 2.x and Psycopg 3 binary dependencies to each Python service and separate database-tool settings/examples; verify dependency installation, explicit-target validation, secret redaction and both existing database-free service check suites.
- [x] 1.2 Implement explicit role/login bootstrap under `database/` with separate runtime and migration credentials, safe repeat behavior and incompatible-role rejection; document usage and verify actual catalog attributes, direct/transitive memberships and no credential overwrite on repeat.
- [x] 1.3 Implement coordinated initialization grants and cleanup for Alembic-created private schemas, with temporary database CREATE revoked on success/failure and expected-owner checks; verify clean initialization failure/retry and that ordinary upgrades need no administrative connection.

## 2. Versioned schema histories and baseline parity

- [x] 2.1 Add independent app/workflow/evaluation Alembic environments, schema-local version tables, fixed schema-owner transitions and per-history advisory locking; verify independent current/head reporting, wrong-owner failures, lock serialization and no cross-service migration privileges, documenting the third restricted history.
- [x] 2.2 Vendor immutable app core/access baseline assets and source-hash manifest into `backend/migrations/`, separating reviewed app objects from role/evaluation setup; verify both app revisions install with actual non-superuser migration credentials, including app-local gate function ownership, PUBLIC execute revocation and function-body-safe driver execution.
- [x] 2.3 Vendor workflow and restricted evaluation baseline assets into their own histories and document credential ownership; verify both install through their own migrators, neither service migrator can query labels and no app/workflow cross-schema foreign keys are introduced.
- [x] 2.4 Implement parity verification against a separately loaded 005 reference cluster; compare all reviewed catalog objects, RLS/owners/ACLs and constraints/functions/indexes, account explicitly for 51 reviewed plus 3 migration tables, and run 005 behavioral verification with documented adapters and a narrow deployment-difference allowlist.
- [x] 2.5 Exercise populated app core-to-access forward upgrade, repeat head/bootstrap, a deliberately failing test revision and disposable downgrade/re-upgrade; verify preserved synthetic evidence/decisions, rollback of failed object/history changes, released locks, unchanged other-history markers and rejection of ordinary-target baseline downgrade or raw-DDL auto-stamping.

## 3. Real-login capability and isolation verification

- [x] 3.1 Add minimal per-service synchronous connection/transaction helpers with a fixed credential-to-capability mapping and transaction-local role/context setup; verify real password-authenticated connections assume exactly the intended role and default logins without role selection fail closed, with no diagnostic endpoint database dependency.
- [x] 3.2 Add actual runtime-login negative tests for cross-service/evaluation access, DDL and direct/transitive assumption of owner/gate/migrator/other-capability roles; verify intended allowed operations still succeed and actual non-superuser migrators cannot read/modify another schema or labels.
- [x] 3.3 Add actual client-login and pooled-connection tests for permitted own-request staged insertion, rejected validated insertion, cross-request/owner-case denial and context/role clearing after commit/rollback/exception; verify the reviewed `current_user=xs_client` guard cannot be bypassed by an inherited login path.

## 4. Developer workflow and integrated acceptance

- [x] 4.1 Add documented per-service `db-upgrade`, `db-current`, `db-check` and root administrative initialization/verification commands; verify README commands in disposable environments, explicit target/credential inputs, failure when requested test prerequisites are absent and guards against resetting the persistent developer target.
- [x] 4.2 Update root/service setup docs and the maintained 005 model/reference README with actual migration paths, ownership, initialization retry and rollback limits; verify local links, secret-free examples and accurate boundaries with 007/009/019 and later business services, without editing archived evidence or claiming 016 owner alignment.
- [x] 4.3 Run both service README checks without PostgreSQL and the complete fresh-cluster migration/parity/real-login integration suite; record versions, commands, results, allowlisted differences and cleanup evidence in the 006 task, then run strict OpenSpec validation, backlog consistency and whitespace/link checks and synchronize only 006's supported delivery status.

## Workflow follow-up

- Review the implementation and evidence before requesting archive. Initialize the persistent local database only through a separate explicit named operation; verification does not perform that deployment.
