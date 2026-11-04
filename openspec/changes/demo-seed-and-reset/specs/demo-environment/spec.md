# Spec Delta

## Purpose

Provide a dedicated, explicitly marked local demo target with two onboarded synthetic owners and prepared synthetic inputs, plus a reset that cannot reach any other database, volume, or credential.

## ADDED Requirements

### Requirement: Dedicated demo target
The demo command SHALL always use one fixed Compose project, one private folder, one PostgreSQL cluster, and the database `xsyncrai_demo`. It SHALL NOT accept a project, folder, host, port, database, or connection URL from the caller, apart from published port numbers.

#### Scenario: Caller tries to select another target
- **WHEN** the command runs with `SYNCRAI_CONFIG_DIR`, `COMPOSE_PROJECT_NAME`, or `COMPOSE_FILE` set to another value, or with a target argument
- **THEN** it exits non-zero before any Docker or database operation

#### Scenario: Ordinary environment is running
- **WHEN** the ordinary project is running while the demo environment is set up, used, reset, and stopped
- **THEN** the ordinary project's containers, volumes, private folder, and database records are unchanged

### Requirement: Proof of the demo target
Before any write or reset, the tool SHALL prove all of the following: the private folder holds the demo claim and no ordinary profile, the database name and host are the fixed values, the database marker equals the claim's token, and the cluster identifier equals the claim's. A name or loopback address alone SHALL NOT be sufficient.

#### Scenario: Correct name without proof
- **WHEN** a database named `xsyncrai_demo` has no marker, another token, or a disposable-harness marker
- **THEN** the operation refuses, names the failed check, and changes nothing

#### Scenario: Marker copied to another cluster
- **WHEN** the marker and token match but the cluster identifier differs from the claim
- **THEN** the operation refuses and changes nothing

#### Scenario: Ordinary private folder
- **WHEN** the demo operations run against a private folder holding an ordinary Compose profile
- **THEN** they refuse before connecting to PostgreSQL

### Requirement: Claiming only a pristine cluster
The tool SHALL record a cluster in the demo claim only when the cluster is pristine: it has no `xsyncrai_demo` database, no project roles, and no application data in its default databases. It SHALL NEVER adopt an existing database or offer a force option.

#### Scenario: Populated cluster
- **WHEN** the cluster holds project roles, another database, or any user table
- **THEN** the claim is refused and the cluster is unchanged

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
A finished demo owner SHALL be verified, and only through the normal flow: a verification request, a single-use token delivered to the demo project's local inbox, and the confirm route. No other mechanism SHALL set the verified state. The tool SHALL report an owner it could not verify as unverified and exit non-zero.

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
Setup SHALL persist only what normal onboarding writes: users, credentials, organizations, memberships, verification tokens, send events, and pre-login contexts. It SHALL create no batch, occurrence, document, client, source, supplier, purchase order, case, analysis, decision, or audit row.

#### Scenario: Intake and case tables stay empty
- **WHEN** setup completes
- **THEN** a catalog-driven count of every other application, workflow, and evaluation table is zero, apart from the migration version tables

### Requirement: Prepared input files
File preparation SHALL write, per organization, only the initial-occurrence runtime files of its assigned development batch, from a freshly generated and verified v0.1 source. Files are prepared only: the tool SHALL NOT submit them, store them in a demo volume, or mount them into any service.

#### Scenario: Prepared inventory
- **WHEN** preparation completes
- **THEN** the first organization has 4 CSV and 2 EML files for one CSV-path batch, the second has 3 CSV and 1 PDF file for one PDF-path batch, and each file matches its plan's digest

#### Scenario: Source fails verification
- **WHEN** the generated source fails `verify`, or render verification reports a defect
- **THEN** nothing is written and the command names the failure, and no golden is rewritten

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

### Requirement: Drift is refused
If an account with a demo email exists but differs from the inventory, including a disabled user, another organization name, or a missing or extra membership, setup SHALL refuse to change it, name the alias and difference, and exit non-zero.

#### Scenario: Altered demo account
- **WHEN** a demo owner's organization name differs from the inventory
- **THEN** setup checks both owners first, changes nothing, and points to `reset`

### Requirement: Partial failure and recovery
An interrupted setup SHALL exit non-zero and leave each owner absent, registered but unverified, or verified. Rerunning the same command SHALL finish the remaining steps without duplicates. A suppressed resend SHALL be reported as a retry with its wait, not as success.

#### Scenario: API stops between owners
- **WHEN** the API stops after the first owner registers
- **THEN** setup exits non-zero, the first owner is intact, and a rerun creates the second owner without changing the first

#### Scenario: Verification cooldown
- **WHEN** a rerun falls inside the 60-second resend limit for an unverified owner
- **THEN** setup exits non-zero, says when to retry, and a later rerun verifies that owner

#### Scenario: Preparation fails first
- **WHEN** `synthetic/.venv` is missing or preparation fails during `setup`
- **THEN** the command exits non-zero before any Docker or database change

### Requirement: Contained reset
Reset SHALL require `--confirm xsyncrai_demo` and the target proof, and SHALL replace only `xsyncrai_demo` with an empty, marked, migrated database. It removes everything in that database, including unrelated records there, and SHALL report how many non-demo accounts it removed. Every other database, role, volume, and private file SHALL be unchanged.

#### Scenario: Missing or wrong confirmation
- **WHEN** reset runs without the exact confirmation
- **THEN** it refuses before connecting to PostgreSQL

#### Scenario: Containment
- **WHEN** reset runs while sentinels exist in another database of the demo cluster, in the default database, in another Compose project, in cluster roles, and in the private folder
- **THEN** every sentinel is unchanged, and only `xsyncrai_demo` has been replaced

### Requirement: Reset recovery
A reset interrupted at any step SHALL leave a state that rerunning the same command completes. The tool SHALL NOT need a manual repair or a force option, and SHALL NOT treat an unmarked `xsyncrai_demo` as recoverable.

#### Scenario: Interrupted at each step
- **WHEN** reset is stopped after creating the replacement, after dropping the old database, and after renaming the replacement
- **THEN** rerunning reset gives one marked, migrated `xsyncrai_demo` and no leftover database

### Requirement: Reset refuses evidence files
Reset SHALL refuse while the demo quarantine or evidence volume holds any file, because database rows and files would diverge. It SHALL NOT delete files. The story that first writes demo files owns extending reset to remove them.

#### Scenario: Evidence file present
- **WHEN** a file exists in the demo evidence volume
- **THEN** reset refuses, reports the count without file names, and the database and file are unchanged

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
The demo SHALL use existing capabilities and migrations, with no new role, grant, schema object, or Compose mount. Administrative access SHALL stay in the one-shot administrative container, and SHALL be limited to creating, marking, and replacing the demo database, initialization, and read-only status queries. Output SHALL contain no password, token, hash, or connection string.

#### Scenario: Output and catalog
- **WHEN** setup, status, and reset output is captured and the catalog is compared with a fresh ordinary initialization
- **THEN** the output holds no secret, and application roles, grants, and schema objects are identical

### Requirement: Separation from fixture seeds and held-out material
The demo SHALL use only the public v0.1 development dataset. It SHALL NOT read or accept a seed, a split, a held-out version, or the private held-out root, and SHALL NOT change a dataset, golden, or commitment. Demo passwords and markers SHALL be unrelated to generation seeds.

#### Scenario: Static and preservation checks
- **WHEN** the demo sources and the repository are inspected after a full run
- **THEN** demo sources name no held-out location, tool, or seed input, and catalogues, goldens, held-out tooling, and commitments are byte-identical

### Requirement: Truthful status
Status and documentation SHALL say that files are prepared and not submitted, and that login, intake, case handling, and end-to-end workflows are not provided by this command until their stories deliver them.

#### Scenario: Status output
- **WHEN** status runs after setup
- **THEN** it reports owners, verification state, and prepared file counts, and states that no file has been submitted

### Requirement: Destructive verification uses disposable targets
Automated destructive tests SHALL create their own uniquely named project, private folder, and volumes, and SHALL remove only those. They SHALL NOT use the demo project or an ordinary project, and an unavailable Docker SHALL fail acceptance rather than skip it.

#### Scenario: Developer resources present
- **WHEN** verification runs while ordinary and demo projects exist
- **THEN** their containers, volumes, and private folders are unchanged afterward
