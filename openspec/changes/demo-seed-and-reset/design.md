# Design

## Context

See [proposal](proposal.md). These current facts shape the approach:

- **Onboarding exists up to verification.** [010](../../../backend/REGISTRATION.md) and [011](../../../backend/VERIFICATION.md) provide CSRF bootstrap, registration, and token verification through Mailpit. Login (012), authorization (013), batches (022), scanning (023), and normalization (024) are To Do.
- **Rows cannot be selectively reset.** `app.register_owner` generates random IDs. `ingestion_occurrences`, `audit_events`, and about 30 other tables have triggers that reject UPDATE and DELETE, and no runtime or gate role is granted DELETE on `users`, `user_credentials`, `organizations`, or `memberships`. A row-level reset would need trigger bypass or a broad new grant.
- **The ordinary project is protected.** [The local guide](../../../localdev/README.md#ordinary-lifecycle-and-upgrades) has no persistent reset and warns against `down --volumes`. `localdev.manage.target()` accepts only `postgres:5432/xsyncrai`.
- **A provenance pattern exists.** `database/cluster.py` marks disposable databases with `COMMENT ON DATABASE`, and downgrades refuse without it. Disposable harnesses own unique projects and remove only those.
- **Build isolation is tested.** The admin image has no `synthetic/` content. Existing tests forbid `synthetic` in Dockerfile COPY lines, any bind mount other than the private folder, and held-out or v0.2 references in services and `localdev`.
- **Runtime fixture trees are clean.** Render plans hold opaque keys. In the current v0.1 output, DB1's and DB2's runtime CSV, EML, and JSON files hold no `DC`, `DB`, or `AS` identifier or outcome word, and their checked identifiers do not overlap. Implementation re-proves this with a test.

## Goals / Non-Goals

**Goals:** one repeatable command; two onboarded owners; verifiable input files; a reset that cannot leave its own database; no weakening of any control.

**Non-Goals:**
- No login, session, batch, upload, scanning, normalization, case, or workflow behavior.
- No end-to-end demonstration (065), reset of an ordinary project, or use of v0.2 or held-out material.
- No protection against a developer who deliberately edits the private folder or uses PostgreSQL superuser access. The proofs stop accidents and misdirection, not a malicious local administrator.

## Decisions

### D1. A dedicated demo project, not a database beside the ordinary one

| Fixed value | Setting |
| --- | --- |
| Compose project | `xsyncrai-demo` |
| Private folder | `.env.compose-demo` (already ignored by `.env.*`; not matched by legacy cleanup) |
| Database | `xsyncrai_demo` in that project's own cluster and volumes |
| Published ports | UI 5183, API 8010, workflow 8011, PostgreSQL 5443, Mailpit 8035, overridable only as port numbers through `SYNCRAI_DEMO_*_PORT` |

`compose.yaml` needs no change. The API already reads its database from the mounted capability file, so the demo folder's `api-auth.json` selects `xsyncrai_demo`. The image's default `xsyncrai` database exists empty in the demo cluster and is never written.

`setup` starts `postgres`, `mailpit`, `api`, `workflow`, and `frontend`. It does not start the scanner, because nothing is scanned, and this avoids its multi-gigabyte, multi-minute warmup.

**Alternatives rejected.**
- A second database in the ordinary cluster shares a superuser password, cluster roles, and a volume with developer data, so a defect could reach them.
- Row-level cleanup in the ordinary database fails on immutable tables and would need new grants.
- Removing the demo volumes as the reset is simple, but it reaches beyond the named database, also deletes scanner signatures unless selected by name, and works outside PostgreSQL's proof of identity.

### D2. Three independent proofs before any write

| Check | Evidence | Stops |
| --- | --- | --- |
| Private claim | `demo-claim.json` (0600) holds a random token and cluster identifier, and no ordinary `.env.database-compose.json` is present | An ordinary folder or profile |
| Fixed target | Host `postgres`, port 5432, database `xsyncrai_demo`, with no target option. Compose DNS resolves only inside the project network | A wrong host, URL, or name |
| Database marker | `COMMENT ON DATABASE` equals `xsyncrai-demo:<token>` | A same-named database, a disposable database, or another demo folder |
| Cluster identifier | `pg_control_system().system_identifier` equals the claim | A marker copied through a dump or a repointed folder |

The wrapper fixes the project and folder and rejects overrides, including `SYNCRAI_CONFIG_DIR`, `COMPOSE_PROJECT_NAME`, and `COMPOSE_FILE`. `SYNCRAI_DB_ADMIN_URL` is not read. A refusal names the failed check and never prints values.

**Claiming.** Setup may record a cluster only when it is pristine: databases are limited to `postgres`, templates, and the default `xsyncrai`; no role starts with `xs_`; and no non-system schema or user table exists in those databases. A fresh volume can therefore be claimed safely, and a populated cluster cannot. There is no force option.

### D3. Accounts use the real HTTP flow, so no bootstrap mechanism exists

`localdev/demo.py` runs in the one-shot admin container as an ordinary HTTP client of `http://api:8000`, using the standard library:

1. Read the state of both owners in a read-only transaction, and refuse drift (D6) before any mutation.
2. For an absent owner: `GET /api/v1/auth/csrf`, then `POST /api/v1/auth/register`, with the exact local Origin, cookie, and proof.
3. For an unverified owner: `POST /api/v1/auth/verification/request`, read the newest message for that recipient from the project's Mailpit, then `POST /api/v1/auth/verification/confirm`.
4. Read the state again. Because new, duplicate, and suppressed requests all answer 202, the database read is the only success signal.

**This is the only development-specific behavior:** the tool can read a local capture inbox. There is no verification bypass, API flag, SQL update, security-definer function, or token shortcut, and normal onboarding code does not change. The 60-second and hourly limits apply, and the tool does not work around them.

**Alternatives rejected.**
- Calling `app.register_owner` and `app.request_verification` directly avoids starting the API. It skips the password policy and hashing in the API, and it means copying `backend/src` into the admin image.
- Setting `verified_at` directly is a real bypass and needs a new grant.
- Leaving owners unverified would make them useless once 012 requires verification.

### D4. Inventory

`localdev/demo_inventory.py` holds aliases, names, and addresses only, as Python because the admin image's ignore file admits only `localdev/*.py`. The batch assignment lives only in `synthetic/demo/`, which services cannot reach.

| Alias | Owner | Organization | Prepared input | Why |
| --- | --- | --- | --- | --- |
| `alder` | `owner@alder-demo.test` | Alder Demo Supply | DB1 CSV run, initial occurrence: 4 CSV and 2 EML files (14 invoice rows) | Mixed clean and exception records, with email evidence |
| `birch` | `owner@birch-demo.test` | Birch Demo Traders | DB2 PDF run: 3 CSV files and 1 invoice PDF | A second input path, one isolated exception, and no identifier shared with `alder` |

DB1's deferred occurrence is excluded because a scripted step (AS10) introduces it. DB1's PDF run is excluded to keep the set minimal. Passwords are 32 random characters, generated once into `demo-owners.json` (0600) in the private folder, and kept across resets. They cannot be used to sign in until 012 exists.

### D5. Exactly what is persisted and what is only prepared

| Layer | Content | Written by |
| --- | --- | --- |
| Persisted in `xsyncrai_demo` | `users`, `user_credentials`, `organizations`, `memberships`, `account_tokens`, `owner_send_events`, `prelogin_csrf_contexts`, and the migration version tables | Existing API routes and migrations |
| Database comment | The marker from D2 | Demo tool, as administrator |
| Private folder | Target profile, capability exports, claim, and generated passwords | Demo tool |
| Prepared on the host | `output/demo/<alias>/` files, derived plan, and `output/demo/manifest.json` | Host preparer |
| Local inbox | Verification messages. They do not need to survive; a stale token simply fails | API |
| **Not created** | Batches, occurrences, documents, clients, upload requests, source records, reference versions, cases, analyses, decisions, audit events, and evidence-volume files | Their stories, through controlled routes |

A test counts every table from the catalog, so a new row anywhere fails rather than going unnoticed.

### D6. Repeat runs and failure are a state machine

| Observed owner state | Action |
| --- | --- |
| Absent | Register, then verify |
| Registered, unverified, consistent | Verify only |
| Verified, consistent | Nothing, and no mail |
| Disabled, other organization name, missing or extra membership, or credential not `argon2id` | Refuse both owners before mutating; point to `reset` |

Identity means the normalized email address. Row IDs are stable across repeats but not across resets. Registration is already atomic, so every interruption leaves one of the first three states, and a rerun continues. A suppressed resend is reported as "retry after about 60 seconds" with a non-zero exit. The per-email and per-source hourly limits can require waiting or `reset`, and the message says so. A session advisory lock taken in the `postgres` database serializes setup and reset.

`setup` prepares files first, so a missing `synthetic/.venv` or failed verification stops before any Docker or database change. Preparation builds in a new temporary folder, verifies, then replaces `output/demo` only when its own manifest is present or the folder is absent. It refuses unknown content there. Repeated runs give identical bytes.

### D7. Reset replaces one database through a recoverable sequence

After `--confirm xsyncrai_demo`, the proofs, and the evidence check, connected to the `postgres` maintenance database:

1. Drop any leftover `xsyncrai_demo_next`, which only this tool creates.
2. `CREATE DATABASE xsyncrai_demo_next TEMPLATE template0`, then add the marker.
3. `DROP DATABASE xsyncrai_demo WITH (FORCE)`.
4. `ALTER DATABASE xsyncrai_demo_next RENAME TO xsyncrai_demo`; the comment follows the database.
5. Run the existing `initialize`, which grants connect rights again and migrates all three histories.
6. Restart `api` so that it drops its stale pooled connection.

| Interrupted state | Rerun does |
| --- | --- |
| Old database present, next database absent or partial | Starts again at step 1 |
| Old and marked next databases present | Same |
| Old absent, next marked | Renames, then continues. Cluster identifier and claim must still match |
| Marked `xsyncrai_demo`, not migrated | `initialize` is idempotent. `setup` also refuses until it is at head |
| `xsyncrai_demo` present but **unmarked** | Refuses. This is never treated as recoverable |

Roles and passwords are cluster-level and are kept. `bootstrap` already validates them without rotating. Reset does not reseed, so `setup` remains the one way to create owners.

**Evidence files.** 021 writes none. The wrapper counts files in `/data/quarantine` and `/data/evidence` through `compose exec api`, and refuses if there are any. **Handoff to 022:** before demo files can exist, extend reset to remove them, or this refusal blocks reset.

### D8. Fixture preparation stays on the host, separate from services

`synthetic/demo/` runs on the host with `synthetic/.venv`. It uses the public v0.1 path only, with no `--dataset`, seed, split, or target option apart from an internal output folder for tests. It generates 017 and render output in a temporary folder, runs both `verify` steps, and copies only the files named by the selected plan. It writes a derived plan with just the selected occurrence, and a manifest of aliases, opaque keys, sizes, and digests.

- **Allowlist copy.** Files come only from `runtime/<token>/`, with no read from `evaluation/`, `render/`, or `controlled/` beyond the plan map used to find the token.
- **Scan.** Prepared output is scanned for plan, batch, and step identifiers, label and control vocabulary, the seed and its ID, and held-out names.
- **Unreachable to services.** `output/` is outside every Docker build context and mount. Existing isolation tests stay in force, and `localdev` gains no reference to `synthetic`.
- **Naming.** Commands and modules say `setup` and `demo`, not `seed`, so they cannot be confused with `seed.json` or the private held-out seed. The module imports nothing from `synthetic.heldout` and reads no `XSYNCRAI_HELDOUT_*` variable.

### D9. Test design

Destructive tests use only the unique project of `scripts/verify_demo.py` (`xs021-verify-<random>`, with its own temporary folder and volumes). It removes only that project and also creates a second unique project as a neighbor. Fast tests never reach Docker. The wrapper's fixed project name is tested with a stub `docker` on `PATH`, so the real `xsyncrai-demo` is never used.

| Area | Test |
| --- | --- |
| Wrong target | Stub-based override refusals, ordinary profile, wrong confirmation, plus real checks for an unmarked database, a foreign token, a disposable marker, a copied marker on the neighbor cluster, and a populated cluster. Each proves that sentinels did not change |
| Repeat runs | IDs, hashes, verification times, and Mailpit counts are unchanged, an unrelated account is untouched, and prepared bytes are identical |
| Isolation | Real `xs_app` transactions deny cross-organization reads and a rolled-back batch insert. Prepared identifiers are disjoint |
| Partial failure | API stopped between owners, Mailpit stopped, cooldown rerun, drift, failed preparation, and reset stopped at each step through an internal fault hook not exposed on the command line |
| Reset containment | Sentinels in a sibling database, the default database, the neighbor project, roles, and the private folder. Evidence file refuses |
| Boundaries | Catalog-driven table counts, role and grant comparison, output scan for secrets, and static checks that `compose.yaml`, Dockerfiles, and ordinary scripts do not invoke the demo |
| Preservation | Goldens, catalogues, held-out tooling, the commitment, and the ordinary project's resources are unchanged |

## Risks / Trade-offs

- **[Prepared files may not satisfy "synthetic intake data"]** → Owner decision O1. Status and documents state the limit plainly.
- **[Extra resource use while both stacks run]** → Different ports and no scanner. `down` retains volumes.
- **[Mail limits slow a failing rerun]** → The message gives the wait. `reset` clears the limits with the rest of the database.
- **[`output/demo` diverges from a later fixture change]** → Each run regenerates and verifies; the manifest records dataset and renderer versions.
- **[PDF bytes differ on another toolchain]** → Tier 1 and semantic checks still gate; the manifest and status report that tier-2 bytes were not compared.
- **[A later story writes demo files]** → Reset refuses until that story extends it (D7).
- **[Marker visible to database logins]** → It is an identity check, not a secret. It grants nothing.
- **[`postgres` access in the admin container]** → Same one-shot container and private folder as the ordinary `initialize`. No long-running service receives it.

## Migration Plan

No schema or data migration. Rollback removes the new files. A developer can then stop the demo with `./scripts/demo.sh down` and, if wanted, delete the demo project's volumes and `.env.compose-demo` manually. The documentation will print that exact command for this project only. No tool runs it.

## Owner decisions needed before implementation

These would change specs or tasks, so they are not deferred. Each has a proposed default, and task 1.1 records the answers.

| # | Decision | Proposed default | Alternative |
| --- | --- | --- | --- |
| O1 | Do prepared files satisfy the backlog's "synthetic intake data"? | Yes for 021, with no intake rows. Submitting through real routes moves to a follow-up after 012, 013, 022, 023, and 024, or to 065 | Hold 021 open until those stories exist |
| O2 | Create an empty `staging` batch per organization? | No. Batch creation belongs to authenticated 022, and a row now pre-empts its idempotency and state rules | One empty batch per organization, through `xs_app` under real RLS |
| O3 | Is a separate demo project the "named development database"? | Yes. Only `xsyncrai_demo` is resettable, and the ordinary `xsyncrai` never is | A reset for a marked database in the ordinary cluster, which this design advises against |
| O4 | Both owners verified? | Yes, through the real flow | Leave one unverified to demonstrate that gate |
| O5 | Fixed, documented demo passwords for presenters? | No. Random per environment, stored privately | Fixed values, which would also need a decision on the policy and on exposure |
| O6 | Is the fixture selection right? | v0.1 DB1 CSV and DB2 PDF | Different batches, or hostile v0.2 inputs later |
| O7 | Update `depends_on` for 021? | Add 011 and 018, which this plan uses and which are Done. Backlog JSON is unchanged until approved | Leave as is, with the dependency recorded only in the task |
