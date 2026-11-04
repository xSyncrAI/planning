# synthetic-heldout-sealing Specification

## Purpose

Generate, seal, and isolate the held-out acceptance cohort: concrete inputs, labels, seeds, and case mappings stay private and evaluator-only, while the repository carries only the public structure plan, scenario templates, tooling, and a non-revealing seal commitment.

## Requirements

### Requirement: Public structure and private material
The repository SHALL contain only the held-out structure plan, scenario-type templates without held-out IDs or values, tooling, and the public commitment. Seeds, concrete inputs, labels, and the mapping from sealed case IDs to plan entries SHALL exist only under the private root and SHALL NOT be printed, logged, or committed.

#### Scenario: Repository scan
- **WHEN** the committed tree and tool output are scanned after sealing
- **THEN** no held-out seed, concrete value, label, or sealed-ID mapping is found

### Requirement: Private root placement
The private root SHALL be an owner-only directory outside the checkout. Sealing SHALL refuse a root inside the repository, under `output/`, inside a Docker build context, or equal to or inside a Compose bind source, and SHALL refuse group- or world-accessible directories or files. Encrypted backup SHALL be documented as the owner's responsibility.

#### Scenario: Root inside the checkout
- **WHEN** the private root resolves inside the repository
- **THEN** sealing stops before generating anything

#### Scenario: Loose permissions
- **WHEN** the evaluator tree is readable by group or others
- **THEN** sealing and verification refuse to continue

### Requirement: Safe existing paths at init
`init` SHALL refuse an existing root, evaluator directory, or seed path that is a symlink or the wrong file type before it creates a seed or changes any permission.

#### Scenario: Existing symlink at init
- **WHEN** `init` finds the private root, its evaluator directory, or the seed path is an existing symlink, including a dangling one
- **THEN** it refuses before writing a seed or changing permissions, leaving no seed at either the root or the link target and the target unmodified

### Requirement: Separate evaluator and submittable material
`runtime-inputs/` SHALL hold only documents and ordered ingestion plans with opaque keys. `evaluator/` SHALL hold the seed, labels, targets, plan and sealed-ID mappings, action steps, intermediate fixture trees, and the seal record. No runtime-input file SHALL contain plan or internal IDs, label vocabulary, scenario or family names, layout names, the seed or its digest, or paths into `evaluator/`.

#### Scenario: Runtime-input leakage scan
- **WHEN** every runtime-input file, including PDF text and metadata, is scanned
- **THEN** no forbidden token, mapping, or evaluator reference is found

### Requirement: Plan conformance
The sealed cohort SHALL match manifest §9 and §7.2, read from the manifest at run time: 18 cases, 15 families, 3 batches, 36 CSV and PDF path runs, P1/P2 9/9, 5 expected auto-clear and 13 expected review, and 6 action steps with their replay rows. Public code SHALL NOT transcribe held-out plan IDs.

#### Scenario: Count mismatch
- **WHEN** a generated cohort differs from the manifest in cases, families, batches, layouts, outcomes, or steps
- **THEN** sealing fails and names the difference

### Requirement: New business values from templates and a private seed
Under a private seed, templates SHALL draw new quantities, unit prices, price changes, receipt compositions, shortfalls, total discrepancies, and dates within public ranges, and SHALL NOT reuse development identities. No held-out case SHALL repeat the business-value signature of any development case.

#### Scenario: Partial receipts
- **WHEN** the partial-receipts template is filled
- **THEN** the received quantities are two seeded positive parts that sum to the seeded invoice quantity

#### Scenario: Renamed development fixture
- **WHEN** a held-out case's quantities, prices, and receipt quantities equal those of a development case
- **THEN** sealing fails without printing the values

### Requirement: Independently authored oracle
Templates SHALL author each expected result, code, issue, link basis, and outcome literally, from contract rules. Arithmetic SHALL only construct inputs and compared values from template relations, and SHALL NOT decide a result. No expected answer SHALL come from a reconciliation implementation. Tests SHALL re-verify every compared value, metric, and authored pass or fail against its relation.

#### Scenario: Price relation
- **WHEN** a price-mismatch case is generated
- **THEN** its authored `fail` (`price_mismatch`) agrees with a nonzero seeded delta, and the price variance equals the delta times the quantity

### Requirement: Seal record, public commitment, and tamper detection
The private seal SHALL record the versions, toolchain, template, manifest, and public catalogue digests, plus the relative path, size, and SHA-256 of every file except the seed and the seal itself. The public commitment SHALL be an HMAC-SHA256 of the canonical seal under a seed-derived key, alongside versions, toolchain, and plan counts, and SHALL NOT include the seed, its digest, any path, or per-file digest.

#### Scenario: Tampered input
- **WHEN** a sealed file is changed, removed, or added after sealing
- **THEN** verification fails and names the relative path

#### Scenario: Edited seal or substituted seed
- **WHEN** the seal record is edited, a different seed is used, or the public commitment is changed
- **THEN** the recomputed HMAC no longer matches and verification fails

### Requirement: Reproducible freezing
Sealing the same seed with the same code and toolchain fingerprint SHALL reproduce identical files, seal, and commitment. A different toolchain SHALL be reported as drift in PDF-dependent files, distinct from content defects.

#### Scenario: Reseal
- **WHEN** a disposable seed is sealed twice into two roots on one toolchain
- **THEN** both seals and commitments are byte-identical

### Requirement: Family and split separation
Families SHALL be computed from concrete business references, not shared files or batches, and SHALL equal the plan's families. The references are shared PO lines and receipts, duplicate candidacy, pricing events, multi-case steps, and near-identical supplier names. Every batch SHALL be single-split. Structured metadata, rendered metadata, and every structured and rendered label SHALL name the held-out split, and sealing SHALL refuse any disagreement.

#### Scenario: Shared file is not a family link
- **WHEN** unrelated cases appear in one invoice CSV or batch
- **THEN** they remain separate families

### Requirement: Development and held-out overlap
Shared schema vocabulary, codes, USD, units, layouts, file names, and display vocabulary SHALL be permitted across splits. Concrete identities SHALL NOT overlap: supplier IDs, names, base names, addresses, and email domains, item codes, PO, receipt, invoice, and corrected numbers, source record IDs, batch, occurrence, and document keys, Message-IDs, and pricing events (supplier and item).

#### Scenario: Colliding identifier
- **WHEN** a seeded held-out PO number equals a development PO number
- **THEN** generation draws another value, or fails naming only the identifier class

### Requirement: Evaluator-only database storage
Database support SHALL use only the existing evaluation tables and grants. These are `SELECT` and `INSERT` for `xs_evaluator`, reached by `SET ROLE` from the evaluator login, without broadening privileges. It SHALL store a seed digest, never the seed. Real label loading SHALL wait until harness-supplied runtime case UUIDs exist; access tests SHALL use disposable data in a disposable database.

#### Scenario: Runtime role query
- **WHEN** a runtime login or the app or workflow migrator queries an evaluation table after disposable rows are loaded
- **THEN** PostgreSQL denies permission, and no app or workflow function, view, or rule depends on the evaluation schema

#### Scenario: No broadening
- **WHEN** the evaluator's privileges are inspected
- **THEN** they are exactly `SELECT` and `INSERT`, with no `UPDATE`, `DELETE`, `TRUNCATE`, or ownership

### Requirement: Bounded container and filesystem evidence
Running application and workflow containers SHALL NOT see the private root, a canary in it, or held-out variables, and service source SHALL NOT reference held-out locations. This evidence covers the current images and Compose definitions only and does not prove future prompt-time isolation. The Docker checks SHALL pass before completion; without Docker that gate remains unverified.

#### Scenario: Canary probe
- **WHEN** a canary is placed in the private root and the service containers run from the project Compose definitions
- **THEN** no mount, variable, path, or token is visible, while a deliberately mounted control is detected

### Requirement: Generation without exposure
The story owner SHALL run the real sealing with the private seed. Development and tests SHALL use disposable seeds and temporary roots and SHALL NOT read the real sealed root. Tool output SHALL report only counts, the commitment, and status. Exposure SHALL be recorded and the version retired.

#### Scenario: Tool output
- **WHEN** sealing or verification runs
- **THEN** standard output and errors contain no seed, concrete value, label, mapping, or private path

### Requirement: Held-out scope boundary
019 SHALL seal only the manifest §9 cohort, its §7.2 steps, and its §7.3 replay rows. Repeated or adversarial families belong to 020, which uses this tooling under a new sealed version. Replay execution, rules, adapters, and evaluation APIs are out of scope.

#### Scenario: Adversarial case request
- **WHEN** a conflicting-email family is proposed for held-out
- **THEN** it is planned under 020 with a manifest revision and sealed as a new version, not added to the 019 seal
