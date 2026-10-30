# Design

## Context

See [proposal.md](proposal.md) for scope and [the reviewed model](../../../../docs/architecture/xSyncrAI-PostgreSQL-Data-Model.md) for business structure. Both services currently have Python 3.13/Poetry environments, Make checks and database-free FastAPI diagnostics, but no Alembic, SQLAlchemy, Psycopg, migration configuration or database settings. The project remains a single checkout with `backend/` and `agentic-workflow/`; do not require the planned repository split.

The [005 reference files](../../../../docs/architecture/ddl/README.md) create 51 tables and use provisioning privileges for role/schema setup, helper ownership and evaluation definitions. Their verified hashes are in [005 evidence](../../../../docs/architecture/ddl/VERIFICATION.md). `001-ownership.sql` mixes cluster roles with schemas; `004-access.sql` mixes app policy/functions with evaluation tables. They cannot be executed unchanged by an ordinary service migrator. The client staged-file CHECK also inspects `current_user='xs_client'`; merely inheriting its privileges changes that guard's behavior.

## Goals / Non-Goals

**Goals:** Version and install the complete reviewed baseline; prove actual login/migration privilege boundaries; support explicit fresh initialization and subsequent non-superuser upgrades; keep migrations reproducible and diagnostics database-independent.

**Non-Goals:** Business endpoints, ORM mappings/repositories, auth/session middleware, live file intake, outcome rules, durable worker implementation, model calls, sealed dataset generation or full Compose integration. Existing SQL helper transactions are baseline storage definitions, not a claim those services are delivered. Normal apply verification uses disposable targets; it does not silently initialize the user's persistent database.

## Decisions

### D1. Full baseline, split by ownership

Install all reviewed tables now rather than defer table creation to later feature stories. This proposal adopts the exploration recommendation as its explicit review scope; later feature stories consume the baseline and add new revisions only as needed. Preserve exact decimal domains, source/conflict identities, immutable guards, RLS, scoped helpers, shared checks and job fencing.

| Owner/history | Planned location | Revision marker | Baseline |
| --- | --- | --- | --- |
| Application | `backend/migrations/` and `backend/alembic.ini` | `app.alembic_version` | 47 app tables, domains/indexes/guards, then app policies/functions/grants |
| Workflow | `agentic-workflow/migrations/` and its `alembic.ini` | `workflow.alembic_version` | 2 tables and reviewed workflow functions/policies/grants |
| Evaluation tooling | `database/evaluation/migrations/` and its `alembic.ini` | `evaluation.alembic_version` | 2 empty restricted tables and evaluator-only grants |

The third history is a small administrative environment using the backend's Python tooling, not a third API or a shared application library. Neither service migrator is an evaluation owner. Without separate evaluation ownership, installing label tables inside the app migration would give that migrator access to labels, contradicting the isolation requirement. 019 owns actual labels/manifests/seeds and tooling, not these empty table definitions.

Two application baseline revisions separate typed storage from access installation and provide a real populated forward-upgrade path to test. Workflow/evaluation each start with one revision. Migration metadata adds three tables beyond the 51 reviewed tables. Each history upgrades independently once bootstrap prerequisites exist; no app/workflow cross-schema FKs or runtime database imports are introduced.

### D2. Cluster bootstrap versus schema creation and upgrades

Add explicit setup tooling under `database/`, documented in `database/README.md`, invoked with an explicit database target. It provisions roles/login memberships and default privilege policy using administrative credentials. It does not create business tables or reuse a service runtime credential. Bootstrap rejects unsafe existing attributes/memberships/ownership rather than silently blessing them, and repeat execution preserves existing credentials unless rotation is explicitly requested.

Alembic performs schema/object initialization. The initial coordinator temporarily grants database CREATE to the relevant non-login owner, then each migration environment explicitly assumes that owner and creates its fixed schema before Alembic creates the schema-local version table. `env.py` performs this prerequisite in the same controlled transaction as version initialization; schema name/owner is fixed by the environment, not caller SQL. Existing schemas must have the expected owner. Outside explicit initialization, a missing schema is an actionable error, not automatic creation.

The coordinator revokes temporary database CREATE from owners after initialization, including on failure. A later initialization retry explicitly grants it again. Ordinary upgrades require only own-schema privileges and run without superuser/database CREATE/CREATEROLE. Database CREATE during initial setup permits creating a new schema, not altering another service's existing schema; do not misdescribe the temporary grant as a PostgreSQL schema-name restriction. Bootstrap is the administrative boundary. No runtime receives this grant.

Schema owners retain their non-login status. App migrator may assume `xs_app_owner` and app-local `xs_gate` only; workflow migrator may assume `xs_workflow_owner` only; evaluation migrator may assume `xs_eval_owner` only. App-owner setup grants CREATE on `app` to non-login `xs_gate` so the app migrator can create/replace gate-owned helpers under that role. It cannot assume another service owner. Runtime cannot assume gate. This replaces superuser-only ownership operations in the reference loader with explicit, tested ownership transitions. All privileged functions retain fixed trusted search paths and revoke PUBLIC execution before the revision commits. The implemented bootstrap grants app owner an app-local INHERIT/SET membership in non-login `xs_gate` for ownership transfers; service runtimes have no path to either role.

Serialize upgrades within a history using a database advisory lock acquired and released on the migration connection; keep per-history keys distinct. Application/workflow upgrades do not mutate common roles; only explicit bootstrap administers those. A combined initializer reports the completion state of each history: three independent transactions are not one cross-history atomic deployment.

### D3. Runtime login identities and transaction scope

Keep the reviewed capability roles non-login. Provision separate runtime login roles mapped one-to-one to `xs_app`, `xs_auth`, `xs_client`, `xs_sync` and `xs_workflow`, plus a separate evaluator-tooling login mapped to `xs_evaluator`; the evaluator is not a service runtime identity. Do not combine auth/client/owner/worker powers into one login. Use explicit PostgreSQL membership options: INHERIT FALSE, SET TRUE, ADMIN FALSE. No runtime membership chain reaches a schema owner, migration login, `xs_gate`, evaluator or another capability. Logins have no superuser, bypass-RLS, role-creation or database-creation attributes. Test both direct and transitive membership.

Grant database CONNECT explicitly to the intended target's login identities and revoke unintended PUBLIC CONNECT/CREATE on that project database. Login names/credential files are target-specific; shared non-login capability names are not a reason to reuse passwords or permit access to another project's database. Do not globally revoke privileges on unrelated databases.

Each unit of work begins a transaction and executes the fixed allowed `SET LOCAL ROLE` for that credential before setting transaction-local organization/user/client context. Omission denies table/function access because the login does not inherit the capability. In particular, a client operation then runs with `current_user=xs_client`, preserving 005's CHECK; a login with merely inherited privileges is not an equivalent deployment. Do not expose arbitrary role/schema selection as an API or interpolate a user-supplied role name.

Provide a minimal connection/transaction helper per service for database verification and later integration, with a fixed allowlist mapping configured credential purpose to capability. Use the same helper in real-login integration tests; it does not wire existing diagnostic endpoints to PostgreSQL or implement authentication middleware. Commit/rollback clears capability and tenant context before a pooled connection is reused; exceptions also roll back. Workflow has no tenant user impersonation path into app data. Application auth/client/sync pools remain separate capabilities even if future processes share an image.

Alternative: turning all non-login capability roles into broadly inherited service powers — rejected because role-dependent guards and least privilege would change. Alternative: run services as `postgres` — rejected by the reviewed specification.

### D4. Dependencies and configuration

Add compatible locked Alembic, SQLAlchemy 2.x and Psycopg 3 dependencies to each service, using Psycopg's binary extra for the local Mac/Linux developer path. Select supported stable versions during apply and record them in lockfiles; do not guess a version from documentation examples. Use the explicit `postgresql+psycopg` dialect and synchronous connections, consistent with the architecture.

Keep database tooling settings in separate settings/modules from mandatory diagnostic settings. Distinct admin, application migration, workflow migration, evaluation migration and runtime credential inputs must not fall back to one shared superuser URL. Use environment variables or restricted local files, not real URLs/passwords in tracked INI/examples or command-line arguments. Produce credential-free examples and redact errors/config representations. Local generated passwords use secure runtime randomness; new local secret files use restrictive permissions and existing `.gitignore` conventions. Do not overwrite `.env.postgres` or existing service environments.

A named target and explicit command are required for initialization/upgrade. Default tests never read an ordinary developer database URL. Tests require disposable-target provenance (container/database identity recorded by their harness), not merely a database name someone can accidentally reuse. A developer may explicitly initialize the existing empty local database after review; testing the migration tool does not imply that operation.

API factories keep no required database connection or migration at import/startup. Existing health routes remain liveness, not readiness. A future DB readiness endpoint belongs with DB-dependent services. Keep Make `check` usable without Docker; add an explicit separate integration target for PostgreSQL tests that clearly fails when requested prerequisites are absent rather than reporting skipped tests as acceptance.

### D5. Immutable migration assets and parity

Vendor SQL definitions into version-owned asset directories under each migration environment with a manifest mapping statements/objects back to 005 source file hashes. Manually split by actual statement ownership: app schema from 002 plus app portions of 004, workflow from 003, evaluation portions of 004 under its own owner. Move cluster role/schema bootstrap statements to the appropriate controlled setup phases. Preserve function bodies and semantics, including the client guard. Do not split SQL naively on semicolons inside PL/pgSQL bodies.

Revisions load only their adjacent immutable assets, never `docs/architecture/ddl/*.sql` at runtime. Explicit SQL is appropriate for domains, functions, triggers and RLS; ORM autogeneration is not a source of truth for this baseline. Use Alembic/SQLAlchemy driver execution that supports these multi-statement/function assets without naive token splitting; exercise it with Psycopg 3 in tests. Applied asset changes require a new revision, not an edited historical file. Each known revision also vendors its expected own-schema catalog. Migration environments validate that footprint before and after operations and fail on drift or a missing expectation; future revisions must include a reviewed expected footprint. The sole reference-loader ownership normalization is non-SECURITY-DEFINER `app.context_uuid`, from provisioning `postgres` to `xs_app_owner` with identical body. Alembic version tables are migration metadata, not tenant business tables; exclude only these named tables from the reference suite's blanket business-table RLS assertion and explicitly verify runtime cannot modify their revision markers.

Build a reference catalog in one disposable cluster with 005's documented loader and a migrated catalog in another using actual migration logins. Compare all reviewed objects: columns/domain definitions, nullability/defaults, PK/unique/FK/check constraints, indexes, triggers, normalized function definitions, policies, RLS flags, owners and ACLs. Normalize only ordering, generated IDs/names and explicitly listed deployment differences. The parity allowlist covers Alembic metadata, login/migrator roles, temporary provisioning authority and necessary helper CREATE privileges; it cannot conceal changed business constraints or broader runtime access. Also run 005 behavioral checks against the migrated baseline, plus real-login tests that 005 did not provide. Reference SQL remains a design/evidence artifact; archive contents are not edited.

### D6. Verification matrix and upgrade lifecycle

| Case | Required evidence |
| --- | --- |
| Fresh initialize | Real bootstrap plus Alembic installs 51 reviewed tables plus three version tables; temporary owner CREATE privileges removed |
| Repeat bootstrap/head | Compatible roles validated, no password rewrite, duplicate object or data change; incompatible privileges rejected |
| Independent histories | App upgrade does not move workflow/evaluation version markers or object definitions; reverse direction also checked |
| Populated forward upgrade | Seed synthetic records at first app revision, apply access revision; records survive, RLS/grants correct |
| Transaction failure | Inject a failing test revision after object creation; its object changes/version update roll back; advisory lock released |
| Actual runtime logins | Password-authenticated TCP sessions deny other schema/evaluation, DDL, helper/migrator/owner role assumption; intended capability works |
| Actual migrator logins | Non-superuser upgrade works in own schema and cannot read/drop/change other-service objects or labels |
| Client identity | Direct login without SET ROLE fails; assumed client role can stage own files but cannot insert validated files, access another request or owner cases |
| Pool reuse | Commit, rollback and exception paths clear role and all context; another organization/request cannot inherit prior scope |
| Catalog and behavioral parity | Comparison to 005 plus its rollback/concurrency checks; explicitly account for migration metadata and harness adapters |
| Credential/target safety | No secrets in normal output; malformed/missing targets fail; destructive harness refuses persistent developer target |
| Scaffold regression | Both service README check suites pass with database absent; current diagnostic behavior unchanged |

Disposable tests may start PostgreSQL 18.6 containers and create synthetic roles/data. Use real password authentication for login tests, not trust connections labeled as login verification. Provisioning/reference loader may use administrator connections only within those disposable clusters. Cleanup removes only harness-created resources by recorded identity; report leftovers on failure. No persistent development database is reset or automatically migrated.

Baseline downgrade is destructive and is disabled for ordinary targets; document and test downgrade/re-upgrade only for explicitly disposable environments. Reverse dependency order removes only revision-owned functions/policies/constraints/tables, without DROP SCHEMA CASCADE or global role deletion. Retain schema/version metadata as appropriate for Alembic base and verify reconstruction. On populated ordinary databases use backup/restore or a forward corrective revision; do not promise lossless baseline rollback. Runtime credentials cannot invoke downgrade authority.

### D7. Commands, documentation and delivery boundary

Add per-service `db-upgrade`, `db-current` and `db-check` Make targets and a root administrative initialization/verification entry point under `database/`. Evaluation commands run under its separate migration credentials using the backend environment. Document ordered prerequisites, target selection, temporary initialization grants, role identities, retry behavior, secret file handling, disposable verification and rollback limits in `database/README.md` and both service READMEs. Update the root setup guide and reviewed model/reference README to distinguish deployed migrations from reference SQL when implementation is actually verified.

No full Compose stack, gateway, Mailpit, scanning dependency or durable worker is added here; 007 and downstream stories retain that scope. Empty evaluation tables do not settle M5's held-out storage/access workflow or mark 019 complete. Do not mark 016 aligned or Done; preserve pending numeric/ID/API/authority alignment. Application users remain global email identities plus memberships, not database logins.

## Risks / Trade-offs

- [A third small history adds setup work] → Keep evaluation administrative and minimal; it preserves the reviewed isolation boundary without a new service.
- [Bootstrap is more privileged than upgrades] → Isolate credentials, validate exact existing attributes/memberships, limit temporary CREATE to explicit initialization and revoke on all exits.
- [Helper ownership requires extra app-local migration privilege] → Permit only app owner/gate transitions, never runtime access or cross-service owner membership; verify actual credentials.
- [SQL snapshots can drift from 005] → Store source hashes and use catalog plus behavioral comparisons with a narrow documented allowlist.
- [Role/context setup omission] → NOINHERIT fails closed and real-login/pool tests exercise the common helper.
- [Full baseline exposes tables before features exist] → Preserve reviewed least-privilege grants and label unimplemented APIs; table presence is not feature completion.

## Migration Plan

Apply first implements and verifies the initialization/upgrade tools entirely in disposable clusters. Baseline revisions are immutable once delivered. An explicit named developer operation can then bootstrap the local target and migrate each history; this is separate from verification and must report the three reached heads and revoked initialization privileges. Future changes append schema-local revisions. Do not auto-stamp existing raw-DDL databases; reject them with an adoption/rebuild explanation. The current user's database is not changed during proposal.

## Open Questions

None blocking this proposal. 009 still owns application onboarding/session policy; 019 owns sealed dataset workflows; 007 owns orchestration. Those integrations consume this boundary without changing the migration or role strategy above. Proposal review may revise the explicit full-baseline scope before apply.
