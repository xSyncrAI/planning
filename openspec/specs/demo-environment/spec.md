# demo-environment Specification

## Purpose

Provide a dedicated, explicitly marked local demo target with two onboarded synthetic owners and prepared synthetic inputs, plus a reset that cannot reach any other database, volume, or credential.

## Requirements

### Requirement: Dedicated demo target
The demo command SHALL always use one fixed Compose project, one private folder, one PostgreSQL cluster, and the database `xsyncrai_demo`. It SHALL NOT accept a project, folder, host, port, database, or connection URL from the caller, apart from published port numbers.

#### Scenario: Caller tries to select another target
- **WHEN** the command runs with `SYNCRAI_CONFIG_DIR`, `COMPOSE_PROJECT_NAME`, or `COMPOSE_FILE` set to another value, or with a target argument
- **THEN** it exits non-zero before any Docker or database operation

#### Scenario: Ordinary environment is running
- **WHEN** the ordinary project is running while the demo environment is set up, used, reset, and stopped
- **THEN** the ordinary project's containers, volumes, private folder, and database records are unchanged

### Requirement: Proof of the demo target
Before any database mutation or reset, the tool SHALL prove all of the following: the private folder holds the demo claim and no ordinary profile, the database name and host are the fixed values, the database marker equals the claim's token, and the cluster identifier equals the claim's. A name or loopback address alone SHALL NOT be sufficient.

#### Scenario: Correct name without proof
- **WHEN** a database named `xsyncrai_demo` has no marker, another token, or a disposable-harness marker
- **THEN** the operation refuses, names the failed check, and changes nothing

#### Scenario: Marker copied to another cluster
- **WHEN** the marker and token match but the cluster identifier differs from the claim
- **THEN** the operation refuses and changes nothing

#### Scenario: Ordinary private folder
- **WHEN** the demo operations run against a private folder holding an ordinary Compose profile
- **THEN** they refuse before connecting to PostgreSQL

### Requirement: Target checks fail closed
If the target identity, database marker, cluster identifier, or private claim is absent, unreadable, malformed, or mismatched, reset and every other write SHALL refuse. An error during a check SHALL count as a refusal. The only exceptions are setup claiming a pristine cluster, and the state in `Reset recovery` that drops nothing and needs a matching marker on the replacement.

#### Scenario: Each proof missing or wrong
- **WHEN** reset runs with no claim, a malformed claim, a claim without a cluster identifier, a mismatched identifier, no marker, or a foreign marker
- **THEN** it refuses, names the failed check, and every database is unchanged

#### Scenario: Check cannot complete
- **WHEN** the marker or identifier query fails
- **THEN** the operation refuses and performs no later step

### Requirement: Ordinary database is never a reset target
Reset SHALL never target the ordinary `xsyncrai` database, in any project or cluster. Destructive statements SHALL use only the fixed demo names, and any other name SHALL be rejected before a statement is built.

#### Scenario: Ordinary name supplied internally
- **WHEN** the reset code is given `xsyncrai` or any other name in a test
- **THEN** it refuses before building a statement

#### Scenario: Default database in the demo cluster
- **WHEN** reset runs while a sentinel exists in the demo cluster's `xsyncrai` database
- **THEN** that database and sentinel are unchanged

### Requirement: Setup preflight
Setup SHALL validate dependencies, a fresh fixture build, the target, and account state in that order before any application or database mutation. A failed check SHALL exit non-zero and name the check, leaving no mutation and only the permitted bootstrap effects.

#### Scenario: Failure before bootstrap
- **WHEN** a dependency is missing or the fresh fixture build fails
- **THEN** no private folder, Docker network, volume, or container is created

#### Scenario: Fresh target
- **WHEN** the cluster is pristine and no owner can exist yet
- **THEN** preflight classifies the target as fresh, and mutations begin only after every check passes

### Requirement: Permitted bootstrap effects
Before target inspection, the tool MAY only create a new demo private folder with its claim token, profile, capability exports, and PostgreSQL password; build images; create the project's network and volumes; and start `postgres`, `mailpit`, and `api`. It SHALL NOT rewrite existing private files. The image's own cluster initialization is part of starting `postgres`.

#### Scenario: Refusal on a fresh project
- **WHEN** preflight fails after services start on a new project
- **THEN** the listed bootstrap effects exist, the claim has no cluster identifier, and no project role, `xsyncrai_demo` database, or password file exists

#### Scenario: Existing project
- **WHEN** preflight runs on an existing private folder
- **THEN** every file's bytes and mode are unchanged

### Requirement: Mutations prohibited during preflight
Until preflight passes, the tool SHALL NOT record a cluster identifier, add a marker, create or alter a database, role, or grant, migrate, write a row, request a CSRF context, register, verify, send mail, generate passwords, or publish prepared output. Database inspection SHALL use read-only transactions.

#### Scenario: Comparison across a failed preflight
- **WHEN** preflight fails at any step on an existing project
- **THEN** logical database content, inbox count, and prepared output are equal before and after

#### Scenario: Attempted mutation
- **WHEN** a test plants a prohibited call or a write in an inspection transaction
- **THEN** the call is detected and the write fails

### Requirement: Claiming only a pristine cluster
The tool SHALL record a cluster in the demo claim only when the cluster is pristine: it has no `xsyncrai_demo` database, no project roles, and no application data in its default databases. It SHALL NEVER adopt an existing database or offer a force option. Only setup MAY claim. An empty, unmarked replacement left by an interrupted first creation does not affect a pristine result.

#### Scenario: Populated cluster
- **WHEN** the cluster holds project roles, another database, or any user table
- **THEN** the claim is refused and the cluster is unchanged

#### Scenario: Private folder without a claim
- **WHEN** the demo private folder holds files but no claim
- **THEN** setup and reset refuse and create no claim

#### Scenario: Interrupted first creation
- **WHEN** first creation stopped and left an empty, unmarked replacement under a matching identifier
- **THEN** setup removes it and completes, and reset still refuses

#### Scenario: Demo volume replaced
- **WHEN** the demo PostgreSQL volume was removed and the new cluster is pristine
- **THEN** the claim records the new cluster identifier and existing private credentials are preserved

### Requirement: Accounts through normal onboarding
Demo owners SHALL be created only through the public CSRF bootstrap and registration routes, so the existing password policy, Argon2id hashing, atomic organization creation, and owner membership apply. The tool SHALL NOT write to account tables and SHALL add no account function, migration, role, or API flag.

#### Scenario: Normal registration is unaffected
- **WHEN** the demo tooling is present in the repository
- **THEN** ordinary registration, verification, and API startup behave the same in every environment, and no route or setting recognizes demo accounts

#### Scenario: Policy still applies
- **WHEN** a demo password fails the registration policy
- **THEN** the API rejects it and the command fails, naming the owner alias and not the password

### Requirement: Explicit verification state
Both demo owners SHALL be verified, and only through the existing flow: a verification request, a single-use token delivered to the demo project's local inbox, and the confirm route. No other mechanism SHALL set the verified state. The tool SHALL report an owner it could not verify as unverified and exit non-zero.

#### Scenario: Owner verified
- **WHEN** setup succeeds
- **THEN** both owners are verified, and their tokens were consumed through the confirm route

#### Scenario: Inbox unavailable
- **WHEN** the demo Mailpit is stopped during setup
- **THEN** the owner stays unverified, the command exits non-zero and reports that state, and no other route marks the owner verified

### Requirement: Demo account inventory
The demo SHALL hold exactly two owners with stable synthetic `.test` email addresses, each with one organization and one owner membership. Passwords SHALL be randomly generated per environment, stored only in the private folder, kept across resets, and never committed or printed.

#### Scenario: Inventory after setup
- **WHEN** setup completes
- **THEN** each demo owner has one credential, one organization with the inventory's name, and one active owner membership

#### Scenario: Identity after reset
- **WHEN** setup runs again after a reset
- **THEN** the email addresses, organization names, and passwords are the same, and database-generated row IDs may differ

### Requirement: Persisted records are enumerated
Setup SHALL persist only what normal onboarding writes: users, credentials, organizations, memberships, verification tokens, send events, and pre-login contexts. It SHALL persist no intake data, including empty batches, and no occurrence, document, client, source, supplier, purchase order, case, analysis, decision, or audit row.

#### Scenario: Intake and case tables stay empty
- **WHEN** setup completes
- **THEN** a catalog-driven count of every other application, workflow, and evaluation table is zero, apart from the migration version tables

### Requirement: Prepared input files
File preparation SHALL write, per organization, only the initial-occurrence runtime files of its assigned batch (v0.1 DB1 CSV or DB2 PDF), from a freshly built and verified source. Files are prepared only: the tool SHALL NOT submit them, store them in a demo volume, or mount them into any service.

#### Scenario: Prepared inventory
- **WHEN** preparation completes
- **THEN** the first organization has 4 CSV and 2 EML files for one CSV-path batch, the second has 3 CSV and 1 PDF file for one PDF-path batch, and each file matches its plan's digest

#### Scenario: Source fails verification
- **WHEN** the generated source fails `verify`, or render verification reports a defect
- **THEN** nothing is written and the command names the failure, no golden is rewritten, and no other batch is substituted

#### Scenario: Different PDF toolchain
- **WHEN** render verification passes on a different toolchain, so tier-2 bytes could not be compared
- **THEN** the prepared manifest and status report that limit

### Requirement: No evaluator material in demo inputs
Prepared files and their manifest SHALL contain no label, plan or case ID, batch or step name, expected outcome, control record, seed, or evaluation file. Selection by batch name SHALL happen only in tooling that services cannot reach.

#### Scenario: Scan of prepared files
- **WHEN** preparation completes
- **THEN** a scan of every prepared file finds no evaluator vocabulary or identifier, and any planted value fails the scan and names the file

#### Scenario: Deferred evidence
- **WHEN** a batch has an occurrence introduced by a scripted step
- **THEN** that occurrence and its files are not prepared, and the derived plan does not list them

### Requirement: Repeat runs converge
Repeating setup SHALL leave existing demo identities unchanged: no duplicate accounts, no credential change, and no verification mail for a verified owner. It SHALL NOT delete or alter records outside the demo inventory, and repeated preparation SHALL produce identical bytes.

#### Scenario: Second run
- **WHEN** setup runs twice
- **THEN** user and organization IDs, password hashes, credential versions, and verification times are unchanged, and no new mail is sent

#### Scenario: Unrelated records
- **WHEN** an unrelated account registers between runs
- **THEN** it is unchanged after the next run

### Requirement: Modified demo accounts are refused
If an account with a demo email differs from the inventory, or exists without its private password, setup SHALL change neither owner, name the alias and difference without values, and exit non-zero. Differences include a disabled user, changed name or address, other organization, non-matching membership, changed credential, or another demo owner in its organization.

#### Scenario: Altered demo account
- **WHEN** a demo owner's organization name differs from the inventory
- **THEN** setup checks both owners first, changes neither, and points to `reset`

#### Scenario: Same-algorithm credential replacement
- **WHEN** a stored hash is replaced by a valid Argon2id hash of another password with the same parameters, and all versions stay 1
- **THEN** setup reports a credential mismatch, changes no row, and sends no mail

#### Scenario: Password file lost
- **WHEN** a demo owner exists and the private password file is missing
- **THEN** setup refuses and does not generate a new password

### Requirement: Credential consistency
For each existing demo owner, preflight SHALL verify the stored hash against the saved password, reading it through the existing restricted credential lookup in a read-only transaction. It SHALL NOT create a session, token, or cookie, rehash, or write. It SHALL NOT be presented as login. Values SHALL NOT appear in output.

#### Scenario: Unchanged account
- **WHEN** the saved password matches the stored hash
- **THEN** preflight passes that owner, and its credential row is byte-identical

#### Scenario: Saved password altered
- **WHEN** the private password file holds another value for an existing owner
- **THEN** setup refuses and reports only the alias and a credential mismatch

#### Scenario: Static boundary
- **WHEN** demo sources are inspected
- **THEN** they add no new grant or credential function, and they call no rehashing or update operation

### Requirement: Partial failure and recovery
An interrupted setup SHALL exit non-zero and leave each owner absent, registered but unverified, or verified. Rerunning the same command SHALL finish the remaining steps without duplicates. A suppressed resend SHALL be reported as a retry with its wait, not as success.

#### Scenario: API stops between owners
- **WHEN** the API stops after the first owner registers
- **THEN** setup exits non-zero, the first owner is intact, and a rerun creates the second owner without changing the first

#### Scenario: Verification cooldown
- **WHEN** a rerun falls inside the 60-second resend limit for an unverified owner
- **THEN** setup exits non-zero, says when to retry, and a later rerun verifies that owner

#### Scenario: Preparation fails first
- **WHEN** `synthetic/.venv` is missing or the fresh fixture build fails during `setup`
- **THEN** the command exits non-zero before any Docker or database change

### Requirement: Contained reset
Reset SHALL require `--confirm xsyncrai_demo` and the target proof, and SHALL replace only `xsyncrai_demo` with an empty, marked, migrated database. It removes everything in that database, including unrelated records there, and SHALL report how many non-demo accounts it removed. It SHALL remove only attributable files from this project's verified quarantine and evidence volumes. Every other database, role, volume, and private file SHALL be unchanged.

#### Scenario: Missing or wrong confirmation
- **WHEN** reset runs without the exact confirmation
- **THEN** it refuses before connecting to PostgreSQL

#### Scenario: Containment
- **WHEN** reset runs while sentinels exist in another database of the demo cluster, in the default database, in another Compose project, in cluster roles, and in the private folder
- **THEN** every sentinel is unchanged, only `xsyncrai_demo` has been replaced, and file removal is confined to verified attributable demo evidence

### Requirement: Reset quiescence
Before any destructive statement, reset SHALL stop every demo service that can write, confirm that only `postgres` and `mailpit` run in the project and that no running container mounts a demo evidence volume, deny all connections to `xsyncrai_demo`, and confirm no session or prepared transaction remains. A failed check SHALL refuse.

#### Scenario: Open session
- **WHEN** a login holds an open transaction as reset reaches the fence
- **THEN** the session ends, its changes roll back, and no later login can connect until reset ends

#### Scenario: Prepared transaction
- **WHEN** the database holds a prepared transaction
- **THEN** reset refuses before any destructive statement, lifts the fence, and restarts recorded services

#### Scenario: Other writer running
- **WHEN** another project container or a container mounting a demo evidence volume is running
- **THEN** reset refuses, lifts the fence, and the database is unchanged

### Requirement: No write after the final evidence check
The final evidence inventory SHALL run after the fence, using read-only mounts, and the running-container check SHALL repeat after it. Reset SHALL count again after file removal and replacement and before granting access. Supported tools SHALL NOT write between inventory and completion; a write by other means SHALL be detected. Every new file writer SHALL participate in quiescence and require a successful database reservation before writing.

#### Scenario: Service restarted after the fence
- **WHEN** `api` is restarted between the fence and the final check
- **THEN** it cannot reach the database, registration creates no row, upload cannot reserve or write a file, and reset refuses and releases before destruction

#### Scenario: File appears before the final count
- **WHEN** an unattributable file is planted before the final inventory
- **THEN** reset refuses, the database is unchanged, and the file remains

#### Scenario: File appears after the final count
- **WHEN** a file outside the captured inventory is planted between the final inventory and the drop
- **THEN** reset detects it before granting access, exits non-zero and leaves the file; if destruction has begun it keeps the fence and recovery journal

### Requirement: No runtime connection before initialization succeeds
From the replacement's rename until the post-check and every migration have succeeded, no runtime login SHALL be able to connect to `xsyncrai_demo`. Runtime logins SHALL receive connect rights only in the final step of initialization. Migration logins MAY connect earlier.

#### Scenario: Interrupted between rename and initialization
- **WHEN** reset stops after the rename, after the post-check, or during migration
- **THEN** every runtime login is denied, and `PUBLIC` holds no connect right

### Requirement: Single operator
Setup, accounts, reset, and stop SHALL exclude each other through a lock held by the demo command. A live holder SHALL cause an immediate refusal, and a lock whose process provably no longer exists SHALL be replaced. Anything uncertain SHALL count as live, and two operators SHALL NOT both be able to replace a stale lock.

#### Scenario: Concurrent commands
- **WHEN** reset starts while setup holds the lock, or setup starts during reset
- **THEN** the second command exits non-zero and changes nothing

#### Scenario: Stale lock
- **WHEN** the lock's process no longer exists
- **THEN** the next command replaces the lock and continues normally

#### Scenario: Reused process ID
- **WHEN** the lock's process ID now belongs to a process with another start time
- **THEN** the lock counts as stale

#### Scenario: Racing for a stale lock
- **WHEN** several commands start together against one stale lock
- **THEN** exactly one proceeds, and the others refuse without changing its lock

### Requirement: Accurate removal count
The number of non-demo accounts that reset reports SHALL be measured after new connections are denied and every other session has ended, on the database it then deletes. Each attempt before the destructive point SHALL measure again. Once the original may be gone, the measured count SHALL be kept. The replacement SHALL NOT start without a measured count, and no runtime login SHALL be admitted while measuring.

#### Scenario: Account committed after reset begins
- **WHEN** an account commits after the reset's journal is written and before the fence
- **THEN** the reported count includes it

#### Scenario: Uncommitted account
- **WHEN** a transaction holding a new account is open as reset reaches the fence
- **THEN** it rolls back, and the reported count excludes it

#### Scenario: Account added after an interrupted release
- **WHEN** a release stops after services restart, an account is added, and reset is run again
- **THEN** the reported count includes that account

#### Scenario: Interrupted after the count
- **WHEN** reset stops at any later step, including after the rename to an empty replacement, and is run again
- **THEN** the reported count is the one measured on the deleted database

### Requirement: Reset recovery
A reset interrupted at any step SHALL leave a state that rerunning the same command completes, with no manual repair or force option, and setup SHALL refuse until then. A refusal before the destructive point SHALL restore access and services. After that point, reset SHALL NOT release its old state. Unmarked or foreign databases SHALL refuse.

#### Scenario: Interrupted at each step
- **WHEN** reset is stopped after each step of its sequence
- **THEN** rerunning reset gives one marked, migrated `xsyncrai_demo`, recorded services running, no journal, and no leftover database

#### Scenario: Setup during an interrupted reset
- **WHEN** setup or accounts runs while the reset journal exists
- **THEN** it refuses and points to reset

#### Scenario: Refusal before the destructive point
- **WHEN** reset refuses at the quiescence or final evidence step
- **THEN** connections are allowed again, recorded services run, no journal remains, and database content is unchanged

#### Scenario: Interrupted release
- **WHEN** a release stops after lifting the fence or after restarting services
- **THEN** the journal remains, setup refuses, and a rerun completes the release

#### Scenario: Fence without a journal
- **WHEN** `xsyncrai_demo` denies connections, or still has the connection limit, and no journal exists
- **THEN** reset and setup refuse

#### Scenario: Original database already dropped
- **WHEN** `xsyncrai_demo` is absent and the replacement holds this claim's marker
- **THEN** reset renames it and continues, dropping nothing

#### Scenario: Nothing recoverable remains
- **WHEN** neither `xsyncrai_demo` nor a marked replacement exists
- **THEN** reset refuses and creates nothing

#### Scenario: Foreign replacement
- **WHEN** a database named as the replacement holds data or another marker
- **THEN** reset refuses, and that database is unchanged

### Requirement: Reset refuses evidence files
Reset SHALL refuse when evidence inventory, attribution or containment cannot be proved. Attributable demo files SHALL be removable only after target proofs, exact confirmation, writer quiescence and a durable recovery journal. Removal SHALL use fixed verified project roots, never caller or database paths. Interruption SHALL preserve enough information to finish removal and database replacement without releasing inconsistent state.

#### Scenario: Evidence file present
- **WHEN** a file exists in a demo evidence volume but cannot be attributed to this project's generated intake storage layout
- **THEN** reset refuses, reports a safe count without file names, and the database and file are unchanged

#### Scenario: Admitted and abandoned demo files
- **WHEN** the verified inventory contains attributable admitted evidence and abandoned attempt files
- **THEN** reset journals the inventory and removes those files only within the verified demo volumes before releasing a fresh database

#### Scenario: Interrupted after file removal
- **WHEN** reset stops after removing some files and before database replacement
- **THEN** runtime access stays fenced, setup refuses, and rerunning reset completes the recorded removal and database replacement

#### Scenario: Neighbor project volume
- **WHEN** another project's volume contains identically named directories and sentinel files
- **THEN** reset never mounts it for removal and every sentinel is unchanged

### Requirement: Nothing destructive is implicit
Setup, reset, and migration SHALL run only from the explicit demo command. API startup, Compose startup, `scripts/compose.sh`, the disposable harnesses, and tests SHALL NOT invoke them against a persistent target.

#### Scenario: Ordinary startup
- **WHEN** a developer runs `./scripts/compose.sh` or starts services
- **THEN** no demo account, database, marker, or file is created or removed

### Requirement: Cross-organization isolation
Demo owners SHALL have no shared membership, and their prepared inputs SHALL share no identifier. Existing database policies SHALL deny each owner's validated context access to the other organization.

#### Scenario: Other organization's context
- **WHEN** a runtime `xs_app` transaction uses the first owner's user ID with the second organization's ID
- **THEN** the second organization and its membership are not readable, and a batch insert for it is denied and rolled back

#### Scenario: Prepared inputs are disjoint
- **WHEN** preparation completes
- **THEN** the two organizations' supplier, purchase-order, and invoice identifiers do not overlap, and each folder lists only its own plan

### Requirement: Database and credential boundaries
The demo SHALL use existing capabilities and migrations, with no new role, grant, schema object, or Compose mount. Administrative access SHALL stay in the one-shot administrative container, limited to creating, marking, fencing, and replacing the demo database, initialization, and read-only queries. Output SHALL contain no password, token, hash, or connection string.

#### Scenario: Output and catalog
- **WHEN** setup, status, and reset output is captured and the catalog is compared with a fresh ordinary initialization
- **THEN** the output holds no secret, and application roles, grants, and schema objects are identical

### Requirement: Separation from fixture seeds and held-out material
The demo SHALL use only the public v0.1 development dataset. It SHALL NOT read or accept a seed, a split, a held-out version, or the private held-out root, and SHALL NOT change a dataset, golden, or commitment. Demo passwords and markers SHALL be unrelated to generation seeds.

#### Scenario: Static and preservation checks
- **WHEN** the demo sources and the repository are inspected after a full run
- **THEN** demo sources name no held-out location, tool, or seed input, and catalogues, goldens, held-out tooling, and commitments are byte-identical

### Requirement: Truthful status
Status and documentation SHALL say that files are prepared and not submitted, and that no intake data is persisted. They SHALL say that login, intake, case handling, and end-to-end workflows are not provided by this command until their stories deliver them.

#### Scenario: Status output
- **WHEN** status runs after setup
- **THEN** it reports owners, verification state, and prepared file counts, and states that no file has been submitted and no intake data is persisted

### Requirement: Destructive verification uses disposable targets
Automated destructive tests SHALL create their own uniquely named project, private folder, and volumes, and SHALL remove only those. They SHALL NOT use the demo project or an ordinary project, and an unavailable Docker SHALL fail acceptance rather than skip it. They SHALL cover wrong-target refusal, reset races, and recovery from each interrupted reset step.

#### Scenario: Developer resources present
- **WHEN** verification runs while ordinary and demo projects exist
- **THEN** their containers, volumes, and private folders are unchanged afterward
