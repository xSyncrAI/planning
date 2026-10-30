# PostgreSQL reference DDL — xSyncrAI-005

This is executable **design/reference SQL**, not Alembic migrations or a deployed application database. Read the [data model and dictionary](../xSyncrAI-PostgreSQL-Data-Model.md) and [task evidence](../../../tasks/xSyncrAI-005.md). Story 006 owns migration histories, login credentials and deployed grants; 008/009 own interface/account policy choices. No application user gets a PostgreSQL login.

The [006 migration tooling](../../../database/README.md) now vendors these definitions into immutable revision assets with independently privileged app/workflow/evaluation histories. Use that tooling for explicit database initialization/upgrades. The SQL here remains the 005 parity reference; normal migrations do not read these mutable documentation files. Verification does not initialize the persistent developer database.

## File order

| File | Purpose |
| --- | --- |
| [001-ownership.sql](001-ownership.sql) | Non-login schema/capability roles and private schemas |
| [002-app.sql](002-app.sql) | Exact domains, account/intake/evidence/case/analysis/review tables, indexes and immutable guards |
| [003-workflow.sql](003-workflow.sql) | Job/attempt storage, idempotent enqueue and fenced claim/progress/result examples |
| [004-access.sql](004-access.sql) | Forced RLS, least-privilege grants, narrow reference SQL transactions and evaluation denial boundary |
| [verify.sql](verify.sql) | Rollback-only positive/negative storage/access checks and transaction-local context reset |
| [verify-concurrency.py](verify-concurrency.py) | Concurrent code consumption, finalize, optimistic-write, resend and revocation checks |

The `xs_gate` non-login role owns narrow SECURITY DEFINER functions; runtime roles cannot switch to it. Functions have fixed trusted search paths and PUBLIC execution revoked. Runtime direct writes are intentionally limited; later service stories implement reviewed write capabilities, not broad table-owner connections. JSON schemas, authorization middleware, HMAC generation, rate limits, scanning, outcome derivation and recovery processes are not implemented by this reference DDL.

## Run in a disposable cluster

From repository root with Docker running, use a unique name beginning `xsyncrai-005-verify-`. The following fixed name is an example; a second run needs a fresh container. Run no SQL from this directory against the existing `xsyncrai` database.

```bash
docker run --detach --name xsyncrai-005-verify-local --network none \
  --tmpfs /var/lib/postgresql \
  --env POSTGRES_HOST_AUTH_METHOD=trust postgres:18.6
docker exec xsyncrai-005-verify-local pg_isready -U postgres
```

Wait for readiness before loading SQL. Trust authentication is confined to this temporary network-isolated cluster with no published ports; it is not the application's credential setup. PostgreSQL 18 data uses the `/var/lib/postgresql` mount. No persistent volume is created.

```bash
docker exec -i xsyncrai-005-verify-local psql -U postgres -v ON_ERROR_STOP=1 < docs/architecture/ddl/001-ownership.sql
docker exec -i xsyncrai-005-verify-local psql -U postgres -v ON_ERROR_STOP=1 < docs/architecture/ddl/002-app.sql
docker exec -i xsyncrai-005-verify-local psql -U postgres -v ON_ERROR_STOP=1 < docs/architecture/ddl/003-workflow.sql
docker exec -i xsyncrai-005-verify-local psql -U postgres -v ON_ERROR_STOP=1 < docs/architecture/ddl/004-access.sql
docker exec -i xsyncrai-005-verify-local psql -U postgres -v ON_ERROR_STOP=1 < docs/architecture/ddl/verify.sql
python3 docs/architecture/ddl/verify-concurrency.py xsyncrai-005-verify-local
```

The SQL suite emits PASS notices and rolls back its fixtures. The concurrency suite requires multiple committed connections, emits PASS lines and leaves synthetic fixtures only in the temporary cluster. It refuses container names outside the verification prefix. It requires Python 3 and Docker, no third-party Python dependencies. Reusing its fixture IDs requires resetting the disposable cluster.

Remove **only the disposable container you created** after verification:

```bash
docker rm -f xsyncrai-005-verify-local
```

Deleting that container destroys its temporary fixtures. It does not touch `xsyncrai-postgres` or `xsyncrai-postgres-data`. The SQL files intentionally fail if loaded twice into the same schema: they are ordered design definitions, not idempotent migrations. Read [verification evidence](VERIFICATION.md) for observed results and remaining service-level checks.
