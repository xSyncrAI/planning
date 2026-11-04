# Design

## Context

See [proposal](proposal.md). These current facts shape the approach:

- **Onboarding exists up to verification.** [010](../../../../backend/REGISTRATION.md) and [011](../../../../backend/VERIFICATION.md) provide CSRF bootstrap, registration, and token verification through Mailpit. Login (012), authorization (013), batches (022), scanning (023), and normalization (024) are To Do.
- **Rows cannot be selectively reset.** `app.register_owner` generates random IDs. `ingestion_occurrences`, `audit_events`, and about 30 other tables have triggers that reject UPDATE and DELETE, and no runtime or gate role is granted DELETE on `users`, `user_credentials`, `organizations`, or `memberships`. A row-level reset would need trigger bypass or a broad new grant.
- **The ordinary project is protected.** [The local guide](../../../../localdev/README.md#ordinary-lifecycle-and-upgrades) has no persistent reset and warns against `down --volumes`. `localdev.manage.target()` accepts only `postgres:5432/xsyncrai`.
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

### D2. Independent proofs before any database mutation

| Check | Evidence | Stops |
| --- | --- | --- |
| Private claim | `demo-claim.json` (0600) holds a random token and cluster identifier, and no ordinary `.env.database-compose.json` is present | An ordinary folder or profile |
| Fixed target | Host `postgres`, port 5432, database `xsyncrai_demo`, with no target option. Compose DNS resolves only inside the project network | A wrong host, URL, or name |
| Database marker | `COMMENT ON DATABASE` equals `xsyncrai-demo:<token>` | A same-named database, a disposable database, or another demo folder |
| Cluster identifier | `pg_control_system().system_identifier` equals the claim | A marker copied through a dump or a repointed folder |

The wrapper fixes the project and folder and rejects overrides, including `SYNCRAI_CONFIG_DIR`, `COMPOSE_PROJECT_NAME`, and `COMPOSE_FILE`. `SYNCRAI_DB_ADMIN_URL` is not read. A refusal names the failed check and never prints values.

**Runtime logins stay out until initialization succeeds.** The replacement's `PUBLIC` connect right is revoked before the rename, and no login holds its own grant on the new database. `guarded_initialize` then runs the existing `bootstrap` with only the three migrator logins, migrates, and runs `bootstrap` with every login last, in one transaction. Runtime logins therefore can't connect from the rename until the post-check and every migration have succeeded.

**Fail closed.** An absent, unreadable, malformed, or mismatched item is a refusal, including a claim with no cluster identifier, a claim file with loose permissions, or a failed marker or identifier query. No error path falls through to a write. A private folder that has files but no claim also refuses; only an absent or empty folder starts a new environment.

**Never the ordinary database.** Destructive statements use only the two constants `xsyncrai_demo` and `xsyncrai_demo_next`. A guard rejects any other name, and `xsyncrai` specifically, before a statement is built. The default `xsyncrai` database in the demo cluster is never written or replaced.

**Claiming.** Setup may record a cluster only when it is pristine: databases are limited to `postgres`, templates, and the default `xsyncrai`; no role starts with `xs_`; and no non-system schema or user table exists in those databases. A fresh volume can therefore be claimed safely, and a populated cluster cannot. There is no force option. Setup alone may claim; reset never does. This is the one case where a cluster identifier may differ: a replaced volume has no data to protect, so setup records the new identifier if the cluster is pristine. The first database is created through the same replacement steps as D7, so a crash cannot leave an unmarked `xsyncrai_demo`. If that crash leaves an empty, unmarked `xsyncrai_demo_next` under a matching identifier, setup still treats the cluster as pristine and removes it.

### D3. Accounts use the real HTTP flow, so no bootstrap mechanism exists

`localdev/demo.py` runs in the one-shot admin container as an ordinary HTTP client of `http://api:8000`, using the standard library:

1. Use the account states read by the preflight (D6). A modified account has already stopped the run.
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
| Private folder | Target profile, capability exports, claim, generated passwords, and, during a reset only, the lock and journal | Demo tool |
| Prepared on the host | `output/demo/<alias>/` files, derived plan, and `output/demo/manifest.json` | Host preparer |
| Local inbox | Verification messages. They do not need to survive; a stale token simply fails | API |
| **Not created** | Batches, occurrences, documents, clients, upload requests, source records, reference versions, cases, analyses, decisions, audit events, and evidence-volume files | Their stories, through controlled routes |

A test counts every table from the catalog, so a new row anywhere fails rather than going unnoticed.

### D6. Preflight, repeat runs, and failure

**Preflight.** Setup validates everything it can before any application or database mutation. Each effect belongs to exactly one class, so "no write" has one meaning:

| Class | Effects | When allowed |
| --- | --- | --- |
| **A. Inspection** | Temporary folder for the fixture build, read-only SQL with `default_transaction_read_only=on` from one-shot containers that are removed afterward, the credential check below, `docker` listings, and `GET /health/live` | Any time |
| **B. Bootstrap** | Exactly: creating the demo private folder with its claim file (token, no identifier), target profile, capability exports, and PostgreSQL password; building images; creating the project's network and volumes; and starting `postgres`, `mailpit`, and `api` | After steps 1 and 2, and before step 3 |
| **C. Mutation** | Recording a cluster identifier; marker; `CREATE`, `DROP`, or `ALTER DATABASE`; `CREATE ROLE`, `GRANT`, or `bootstrap`; migration; any DDL or row; `GET /api/v1/auth/csrf`, which writes a pre-login row; registration; verification; mail; generating the password file; and publishing `output/demo` | Only after step 5 passes |

| Order | Check | Details |
| --- | --- | --- |
| 1 | Dependencies | `synthetic/.venv` for fixture work, port numbers, and no ordinary profile or journal in the private folder. Any existing claim and password file must be readable, private, and non-empty; the claim's content is checked at step 4. Docker and Compose are probed last, after step 2, so that a fixture failure makes no Docker call |
| 2 | Fixture inventory | Fresh v0.1 build in a temporary folder, both `verify` steps, the expected file inventory, digests, the evaluator scan, and disjoint organizations. Nothing is published yet |
| 3 | Services | Demo `postgres`, `api`, and `mailpit` healthy |
| 4 | Target | Classified read-only as **fresh** (pristine, may be claimed), **claimed** (every D2 proof holds), or **interrupted** (D7). Anything else refuses |
| 5 | Account state | On a claimed target with an application schema, both owners are read and their credentials checked |

**What each failure leaves.** A failure at step 1 or 2 leaves no Class B effect. A later failure leaves only Class B effects, which the message lists and which stay for inspection.

**What Class B does to PostgreSQL.** On a new volume, the image's own `initdb` creates the cluster, `postgres`, the templates, and the empty default `xsyncrai`. API startup does not connect or migrate. This is why a pristine cluster can be recognized afterward. A restart of an existing cluster may replay its log, which changes no logical content.

**Existing private folders are never rewritten.** Class B applies to an absent or empty folder, and it writes the claim first. If a crash interrupts it, a claim with no identifier lets the next run finish creating the missing files, without changing existing ones. Any other folder is read only, and a folder with files but no claim refuses (D2).

`accounts` runs every step except the fixture inventory, and `files` runs steps 1 and 2 only, then publishes.

**Modified accounts are rejected and not changed.** A demo email counts as modified if the user is disabled; its display name or address differs; its organization name differs; it has a missing, revoked, non-owner, or additional membership; another demo owner shares its organization; its credential is not `argon2id`, or its user or credential version is not 1; or **its stored hash does not verify against its saved password**. An existing owner with a missing password file also refuses, because a new password would not match the stored hash.

**Credential consistency.** Algorithm and version checks cannot detect a hash replaced with one for a different password. So for each existing owner, including an unverified one, the preflight:

1. Calls the existing `app.credential_lookup(email)` through the restricted auth login and `SET LOCAL ROLE xs_auth`, in a read-only transaction. This is the function intended for login, so it needs no new grant and no administrator read of credentials. A disabled user returns no row, which counts as modified.
2. Calls `pwdlib`'s `verify(saved_password, stored_hash)` with the backend's Argon2id configuration. `pwdlib` is already a main backend dependency in the admin image, so no Dockerfile or backend source change is needed.
3. Discards both values, and reports only the alias and `credential mismatch`.

This creates no session, token, or cookie, and it calls no authentication route, because no login route exists yet. It never rehashes or writes: `verify_and_update` is forbidden, and a static test enforces that. It proves consistency between two values the tool already holds, and it does not stand in for login (012). A hash of the same password with other Argon2id parameters still verifies, and that is not drift, because the saved password still works.

| Observed owner state | Action |
| --- | --- |
| Absent | Register, then verify |
| Registered, unverified, consistent | Verify only |
| Verified, consistent | Nothing, and no mail |
| Modified (list below) | Refuse both owners before any mutation and change neither; point to `reset` |

Identity means the normalized email address. Row IDs are stable across repeats but not across resets. Registration is already atomic, so every interruption leaves one of the first three states, and a rerun continues. A suppressed resend is reported as "retry after about 60 seconds" with a non-zero exit. The per-email and per-source hourly limits can require waiting or `reset`, and the message says so. A session advisory lock taken in the `postgres` database serializes setup and reset.

Publishing replaces `output/demo` only when its own manifest is present or the folder is absent, and it refuses unknown content there. Repeated runs give identical bytes.

### D7. Reset replaces one database through a recoverable sequence

**Writers.** These are all the demo project's writers:

| Writer | Reaches | Stopped by |
| --- | --- | --- |
| `api` | Database, quarantine, evidence | Stopping the container, then the database fence |
| `workflow` | Holds no database setting today; a later worker could | Stopping the container, then the fence |
| One-shot `admin` runs and a concurrent `demo.sh` | Database | Host lock, advisory lock, and the running-set check |
| Any login through the published port | Database | The fence, and terminating sessions |
| Any other container mounting a demo evidence volume | Files | The mount check, which refuses |

`frontend` and `mailpit` write neither. `frontend` is stopped anyway, because it is a route to `api`, and `mailpit` stays running.

**Quiescence protocol.** `demo.sh reset` acquires the host lock: an atomically created symbolic link in the private folder whose value is host, process ID, and process start time, removed only by its owner on exit. A live holder refuses at once, with no waiting. `setup`, `accounts`, and `down` take the same lock.

**A lock can't be stolen from a live process.** Only a holder that is provably gone loses the lock: same host, and either no such process or a different start time, which detects a reused process ID. Anything uncertain counts as live. Judging and replacing a stale lock happens under a second atomic link, `.demo-lock.takeover`, so two operators can't both judge it, and a lock acquired after one judgment can't be overwritten by another. An interrupted takeover refuses and names the file, rather than guessing.

| Step | Action | Failure |
| --- | --- | --- |
| 1 | Check the confirmation, D2 proofs, and any journal, read-only, with `postgres` running | Refuse. Nothing changed |
| 2 | Write journal `reset-state.json`, phase `quiescing`, listing the services now running, with no account count yet, because writers still run | Refuse |
| 3 | Stop `api`, `workflow`, and `frontend`. **Quiet check:** running project containers, including one-shot ones, are a subset of `postgres` and `mailpit`, and no running container of any project mounts the demo `quarantine` or `evidence` volume | Release |
| 4 | **Fence and count:** set `CONNECTION LIMIT 0`, hold one read-only connection, then `ALLOW_CONNECTIONS false`. End every other session, confirm no prepared transaction, **count accounts outside the inventory on the held connection**, and record the count in the journal. Close the connection and confirm no session remains, within a time limit | Release |
| 5 | **Final evidence check:** count files through a one-shot container with both volumes read-only, then repeat the quiet check | Release |
| 6 | Journal phase `replacing` | No release from here |
| 7 | `CREATE DATABASE xsyncrai_demo_next TEMPLATE template0`, add the marker, and `REVOKE CONNECT ... FROM PUBLIC`. A leftover is first removed only if it holds this claim's marker, or is unmarked and has no non-system schema or user table. Any other leftover refuses | Stay fenced |
| 8 | `DROP DATABASE xsyncrai_demo WITH (FORCE)` | Stay fenced |
| 9 | `ALTER DATABASE xsyncrai_demo_next RENAME TO xsyncrai_demo`. The comment follows, and the new database is not fenced. No login can connect yet | Rerun renames |
| 10 | Journal phase `replaced`. **Post-check:** stop services again, because a rerun can arrive after they restarted, then repeat the evidence count and quiet check | Stop before step 11 |
| 11 | Run the existing `initialize`, which grants connect rights and migrates all three histories | Rerun |
| 12 | Start the recorded services, delete the journal, and release the lock | Rerun |

**The removal count.** Reset reports accounts removed from the state it actually deleted. A fenced database accepts no connection, even from a superuser, so the held connection opens first. `CONNECTION LIMIT 0` admits only a superuser while it opens, including on a rerun that must briefly reopen an already fenced database, so a runtime login is never admitted. The count runs after new connections are denied and every other session has ended, so nothing can change it before the drop, and an uncommitted transaction has rolled back. In phase `quiescing`, each attempt measures again, because services may have run since an earlier attempt. From phase `replacing`, the count is kept and never re-measured, because the original is fenced or gone, and a rerun may see only the empty replacement. The replacement can't start without a measured count.

**Release** means: restore the connection limit, lift the fence, restart the recorded services, and delete the journal, in that order. The database and files are then unchanged. If any part fails or is interrupted, the journal stays, setup keeps refusing, and a rerun resolves it.

**Why no write can land between step 5 and step 8.**
- Every container that could write has stopped, and the quiet check runs after the count.
- The fence denies every database connection, so a restarted `api` cannot authenticate or authorize a request, and it cannot complete a write. A restarted `api` also fails the repeated quiet check.
- A concurrent `demo.sh` cannot pass the host lock.
- **The bound:** a developer who deliberately writes into a volume with their own tool between steps 5 and 8 is outside the threat model in Non-Goals. The post-check at step 10 detects it, stops before granting access, and leaves the journal in place.

| State on rerun, with claim and cluster identifier matching | Result |
| --- | --- |
| No journal; marked, unfenced main; next absent, marked, or unmarked and empty | A new reset from step 1 |
| Journal `quiescing`; main fenced or unfenced | Resumes from step 3 and counts again. A refusal releases |
| Journal `replacing`; marked main present | Repeats steps 3–5, fencing again if needed, then step 7. This also covers a crash just after step 9, where main is the empty new database. A refusal stays fenced, because this reset already passed its point of no return |
| Journal `replacing`; main absent, next marked | Renames, then continues. **This is the only state without a marker on main.** It drops nothing, and the marker on next must match |
| Journal `replaced`; files or unquiet | Refuses again and grants no access until resolved. 021 deletes nothing |
| Journal `replaced`; quiet and no files | Continues at step 11 |
| Fenced main, or a leftover connection limit, without a journal | Refuses. The tool did not leave that state |
| Main present but unmarked or foreign | Refuses |
| Main absent and next absent, unmarked, or foreign | Refuses. Reset never creates a target from nothing |
| Next holds data without this claim's marker | Refuses |
| Claim absent, malformed, or without an identifier, identifier mismatched, or journal malformed | Refuses before any database statement |

While a journal exists, `setup` and `accounts` refuse and point to `reset`. First creation by setup uses only steps 7 and 9, with no main and no journal, and setup itself finishes a rename if that sequence was interrupted.

Roles and passwords are cluster-level and are kept. `bootstrap` already validates them without rotating. Reset does not reseed, so `setup` remains the one way to create owners.

**Evidence files.** 021 writes none. Step 5 refuses if any exist or if the count fails, and it removes nothing.

### Handoff to 022

022 must extend reset before any story can write a file to a demo volume. Until then, reset refuses. The extension must:

- Keep every D2 proof, the exact confirmation, and the D7 quiescence protocol ahead of any file or database change.
- Keep the invariant behind the fence: no file write without a successful database transaction first. If a story needs a write that does not depend on the database, it must add its own fence for that writer before reset can rely on this design.
- Add every new writer to the D7 writer table and quiet check.
- Remove files only from this project's `quarantine` and `evidence` volumes, and never by a path taken from database rows or the caller.
- Define an order that recovers from interruption, so that files and rows cannot silently diverge after a rerun.
- Add its own containment tests for sentinels in a neighbor project's volumes and for interruption between file and database steps.
- Keep the refusal for anything that it cannot attribute to the demo project.

The same applies to any later story that writes demo files first. 021 adds no removal code.

### D8. Fixture preparation stays on the host, separate from services

`synthetic/demo/` runs on the host with `synthetic/.venv`. It uses the public v0.1 path only, with no `--dataset`, seed, split, or target option apart from an internal output folder for tests. It generates 017 and render output in a temporary folder, runs both `verify` steps, and copies only the files named by the selected plan. It writes a derived plan with just the selected occurrence, and a manifest of aliases, opaque keys, sizes, and digests.

- **Allowlist copy.** Files come only from `runtime/<token>/`, with no read from `evaluation/`, `render/`, or `controlled/` beyond the plan map used to find the token.
- **Scan.** Prepared output is scanned for plan, batch, and step identifiers, label and control vocabulary, the seed and its ID, and held-out names.
- **Unreachable to services.** `output/` is outside every Docker build context and mount. Existing isolation tests stay in force, and `localdev` gains no reference to `synthetic`.
- **Naming.** Commands and modules say `setup` and `demo`, not `seed`, so they cannot be confused with `seed.json` or the private held-out seed. The module imports nothing from `synthetic.heldout` and reads no `XSYNCRAI_HELDOUT_*` variable.

### D9. Test design

Destructive tests use only the unique project of `scripts/verify_demo.py` (`xs021-verify-<random>`, with its own temporary folder and volumes). It removes only that project and also creates a second unique project as a neighbor. Fast tests never reach Docker.

Wrapper behavior is tested two ways, and the real `xsyncrai-demo` is never used. Stub tests run `scripts/demo.sh` with a stub `docker` on `PATH`. The harness also runs a copy of the real wrapper against real disposable projects, with only its project and folder constants replaced. In that copy alone, `# fault-point` comment lines become a kill or a planted action. Inside a single statement sequence, the harness calls `localdev.demo` functions in a one-shot container with `--entrypoint python`. The fault hook there is a function argument, so no command-line option or environment variable reaches it.

| Area | Test |
| --- | --- |
| Wrong target | Stub-based override refusals, ordinary profile, wrong confirmation, the name guard for `xsyncrai`, plus real checks for each absent or mismatched item: claim, identifier, marker, foreign token, disposable marker, a copied marker on the neighbor cluster, and a populated cluster. Each proves that sentinels did not change |
| Preflight boundary | **Prohibited:** a recording fake fails on any Class C call during preflight, and a planted write in an inspection transaction fails. A real failure at each step leaves logical database content, private folder bytes and modes, inbox count, and `output/demo` digests equal before and after. **Permitted:** a failure after step 3 on a fresh project leaves exactly the listed Class B effects, with a claim without an identifier, no `xs_` role, no `xsyncrai_demo`, and no password file. A failure at step 1 or 2 leaves no folder, volume, or container |
| Credential drift | Replace a stored hash with a valid Argon2id hash of another password, using the same parameters, and keep versions at 1. Setup refuses both owners, and every row is unchanged with no mail. Also: altered saved password, disabled user, and an unchanged account that verifies. Hash and password never appear in output |
| Removal count | Planted accounts at fixed points: committed after step 2, committed after step 3, added after an interrupted release, and an open transaction that the fence rolls back. A kill at each later step, and a fault inside the fence's own sequence, keep the count right |
| Reset race | Deterministic, at planted points: an open transaction at step 4 is rolled back; a prepared transaction refuses and releases; a one-shot container or `api` restarted between steps 4 and 5 refuses and releases; a capability login after step 4 is denied; a restarted `api` returns an error for registration with no row created; a file planted before step 5 refuses and releases; a file planted between steps 5 and 8 is caught at step 10 with access withheld; a concurrent reset or setup gets `busy`; a stale lock is replaced |
| Repeat runs | IDs, hashes, verification times, and Mailpit counts are unchanged, an unrelated account is untouched, and prepared bytes are identical |
| Isolation | Real `xs_app` transactions deny cross-organization reads and a rolled-back batch insert. Prepared identifiers are disjoint |
| Partial failure | API stopped between owners, Mailpit stopped, cooldown rerun, modified accounts, failed preparation, and reset stopped after each of the 12 steps through the fault argument, followed by recovery, and each row of the D7 state table |
| Reset containment | Sentinels in a sibling database, the default database, the neighbor project, roles, and the private folder. Evidence file refuses |
| Boundaries | Catalog-driven table counts, role and grant comparison, output scan for secrets, and static checks that `compose.yaml`, Dockerfiles, and ordinary scripts do not invoke the demo |
| Preservation | Goldens, catalogues, held-out tooling, the commitment, and the ordinary project's resources are unchanged |

## Risks / Trade-offs

- **[Prepared files read as persisted intake data]** → O1 settles the scope. Status and documents say that files are prepared, not submitted or persisted.
- **[Extra resource use while both stacks run]** → Different ports and no scanner. `down` retains volumes.
- **[Mail limits slow a failing rerun]** → The message gives the wait. `reset` clears the limits with the rest of the database.
- **[`output/demo` diverges from a later fixture change]** → Each run regenerates and verifies; the manifest records dataset and renderer versions.
- **[PDF bytes differ on another toolchain]** → Tier 1 and semantic checks still gate; the manifest and status report that tier-2 bytes were not compared.
- **[A later story writes demo files]** → Reset refuses until that story extends it (D7).
- **[The real project is not used in automation]** → Destructive tests must not use `xsyncrai-demo`. A copy of the real wrapper runs end to end on disposable projects, differing only in its project and folder constants. The first real run is a manual step that needs the owner's authorization.
- **[A slow service delays stopping]** → Compose's stop timeout applies. The quiet check decides, so a service still running refuses and releases.
- **[Lock depends on the process ID]** → Only a process that no longer exists loses the lock. Direct `docker compose` use bypasses the lock, but it cannot pass the fence or the quiet check.
- **[Marker visible to database logins]** → It is an identity check, not a secret. It grants nothing.
- **[The admin container reads a password hash through the auth login]** → Same one-shot container, read-only transaction, and existing grant. Values are discarded and never printed.
- **[`postgres` access in the admin container]** → Same one-shot container and private folder as the ordinary `initialize`. No long-running service receives it.

## Migration Plan

No schema or data migration. Rollback removes the new files. A developer can then stop the demo with `./scripts/demo.sh down` and, if wanted, delete the demo project's volumes and `.env.compose-demo` manually. The documentation will print that exact command for this project only. No tool runs it.

## Owner decisions

The owner approved O1–O7 on November 3, 2026, with these conditions. Implementation still needs a successful independent plan review and separate authorization.

| # | Decision | Approved outcome |
| --- | --- | --- |
| O1 | Scope of "synthetic intake data" | Prepared files satisfy 021. Submission, staging, and reconciliation are out of scope, and nothing may claim that intake data is persisted |
| O2 | Empty batches | None are created |
| O3 | Named development database | The dedicated `xsyncrai_demo`. Reset must never target the ordinary `xsyncrai` |
| O4 | Verification | Both owners are verified through the existing registration and email verification flow |
| O5 | Passwords | Random per environment and stored privately. Credentials are never committed or logged |
| O6 | Fixtures | v0.1 DB1 CSV and DB2 PDF, subject to verification from a fresh build. A failed check stops setup and returns to the owner; there is no substitute batch |
| O7 | Dependencies | 011 and 018 are added to the backlog |

**Why the new dependencies are necessary.** 011 provides the verification routes and mail delivery that O4 requires. 018 renders the EML files for DB1 and the PDF for DB2, which O6 selects, and writes the plans that the preparer copies from. Both are Done, so neither blocks this story.

**Additional conditions**, carried into the specs and tasks: reset fails closed (D2, D7); setup runs a preflight before writes (D6); modified accounts are rejected unchanged (D6); the 022 handoff is documented ([above](#handoff-to-022)); interrupted-reset recovery and wrong-target refusal are tested (D9); and database protections, onboarding rules, and evaluation-data separation are not weakened.
