# Proposal

## Why

xSyncrAI-006 must turn 005's reviewed PostgreSQL design into reproducible migrations and usable restricted database credentials. Current services have no migration environment or database dependencies, and the reference SQL was verified with provisioning privileges rather than actual service logins.

## What Changes

- Install the complete reviewed 005 baseline: 47 application tables, 2 workflow tables and 2 restricted evaluation tables, plus domains, constraints, functions, policies and grants; Alembic metadata is additional.
- Add independent application/workflow Alembic histories and a small separately privileged evaluation history, without granting either service migrator access to labels.
- Separate privileged role/bootstrap setup from ordinary schema upgrades; issue distinct migration and runtime login credentials with explicit role membership.
- Require transaction-local assumption of the intended runtime capability role so inherited login privileges cannot bypass guards that inspect `current_user`.
- Vendor immutable baseline SQL into revision-owned assets, verify catalog/behavior parity with 005 and test fresh initialization, forward upgrades, repeat execution, failure rollback and real-login isolation.
- Add explicit developer migration/verification commands and safe configuration. Preserve credential-free diagnostic startup and keep migrations out of API startup.

## Capabilities

### New Capabilities

- `database-lifecycle`: Reproducible database initialization, independently versioned schema upgrades, restricted login provisioning and verification of deployment privilege boundaries.

### Modified Capabilities

None. Existing storage/access specifications remain the semantic baseline; this change deploys them without redesigning business rules. Application/workflow diagnostic startup contracts remain unchanged.

## Impact

Story [xSyncrAI-006](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-006--create-database-migrations-and-service-roles), To Do/Unassigned; dependencies 001, 003 and [005](../../../../tasks/xSyncrAI-005.md) are Done. Plan scope adopts the complete reviewed baseline recommended in exploration, rather than adding tables incrementally per future feature; this is explicit for proposal review, not permission to deploy now.

Apply affects Python manifests/lockfiles, per-service Alembic/configuration/Make targets, database bootstrap/evaluation tooling, integration tests and maintained setup docs. Source: [reviewed data model](../../../../docs/architecture/xSyncrAI-PostgreSQL-Data-Model.md), [reference SQL](../../../../docs/architecture/ddl/README.md), and [005 archive](../2026-10-29-design-postgresql-ownership-model/proposal.md). No new business endpoints, ORM model layer, auth flow, queue worker, held-out dataset or full Compose environment is included. 007 owns orchestration, 009 account policy, 019 evaluation data, and later service stories own runtime business behavior. Applying 006 verifies in disposable databases; migrating the persistent developer database is an explicit named operation, not a test side effect.
