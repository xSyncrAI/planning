# synthetic-fixture-generation Specification

## Purpose

Generate the development fixture records of fixture contract v0.1 reproducibly from a seed and a declarative scenario catalogue, keeping runtime inputs, rendering sources, and evaluation-only labels separate, and never producing held-out material.

## Requirements

### Requirement: Development-only generation
The generator's public catalogues, command line, and outputs SHALL cover only development fixtures: DC01–DC69 and DB1–DB20 in v0.1, and DC70–DC99 and DB21–DB28 in v0.2. They SHALL NOT contain held-out recipes, values, labels, seeds, or sealed-ID mappings. The CLI SHALL offer no held-out option. Only the 019 sealing tool MAY invoke the engine with private inputs from outside the repository.

#### Scenario: Held-out request
- **WHEN** a user looks for a way to generate the held-out plan H01–H18 through the generator
- **THEN** the generator has no catalogue entry, option, or seed for it, and held-out generation remains with the xSyncrAI-019 sealing tool

#### Scenario: Engine reuse keeps development outputs
- **WHEN** the 019 tool invokes the engine with private inputs
- **THEN** the development catalogue, CLI defaults, outputs, and golden digests are unchanged, and the held-out guard still rejects held-out IDs in the public catalogue

#### Scenario: Injection points default off
- **WHEN** the generator runs without naming a dataset
- **THEN** the v0.2 options are inactive, and v0.1 output matches its golden digests byte for byte

### Requirement: Byte-reproducible output
For the same seed, generator version, and catalogue, generation SHALL produce byte-identical files with identical names and paths. Output SHALL NOT depend on the wall clock, locale, environment, file-system order, or the implementation of a library pseudo-random algorithm. Committed golden digests SHALL pin the development output.

#### Scenario: Two runs
- **WHEN** the development dataset is generated twice into separate empty directories
- **THEN** every file is byte-identical and matches the committed golden digests

#### Scenario: Different machine time
- **WHEN** generation runs at a different time or with a different locale
- **THEN** no output byte changes

### Requirement: Seed governs only constrained presentation values
Every value that determines an expected check result or outcome SHALL be authored in the catalogue. That includes quantities, prices, stated amounts, receipt totals, units, currencies, link references, and malformed raw text. The seed SHALL drive only identifiers, opaque keys, names, addresses, descriptions, and dates. Any of these that affect identity, evidence, or applicability SHALL be generated under explicit catalogue constraints.

#### Scenario: Changed seed
- **WHEN** the development dataset is generated with a different seed
- **THEN** identifiers, keys, names, and dates change, while every authored business value, expected label, and count stays the same

#### Scenario: Labels resolve to their own seed's evidence
- **WHEN** the dataset is generated under each tested seed
- **THEN** every expected link, candidate, PO-line key, compared-value citation, and provenance target resolves to that seed's generated rows in the same batch, and outcomes and check results are compared across seeds separately from those seed-dependent identifiers

### Requirement: Seed-sensitive relationship invariants
Generation SHALL enforce, and tests SHALL check under more than one seed, every relationship a seeded value can affect: supplier-name ambiguity and remit-to matching, absence of undeclared near-identical names, declared date order, duplicate invoice-number equality and other numbers' distinctness, and identifier character constraints. Unchanged labels alone SHALL NOT be taken as proof.

#### Scenario: Ambiguous supplier under another seed
- **WHEN** the dataset is generated with a second seed
- **THEN** DC15's invoice name is near-identical to both candidate suppliers, its remit-to address equals exactly one master address, and the invariant tests pass

#### Scenario: Pricing notice dates
- **WHEN** DC04 and its supplier notice are generated under any tested seed
- **THEN** the notice date precedes the stated effective date, which precedes or equals the invoice date

### Requirement: Independent value derivation
Each generated identifier, key, address, and date SHALL be derived from the seed and a stable path naming its batch, record, and field, so that changing one catalogue entry does not change those values for other entries. Supplier names MAY instead come from a seeded permutation, so that distinctness is guaranteed; this exception SHALL be documented.

#### Scenario: Edited case
- **WHEN** one case's authored quantity is changed in the catalogue
- **THEN** the generated identifiers and keys of every other case are unchanged

### Requirement: Manifest conformance
The catalogue SHALL enumerate exactly the development cases, families, batches, paths, layouts, and expected initial outcomes of manifest §4–§5. That is 69 cases in 52 families and 20 batches, with 13 `auto_cleared` and 55 `awaiting_review` initial outcomes, and DC69 introduced only by AS10.

#### Scenario: Drift from the manifest
- **WHEN** a catalogue entry's family, batch, path, layout, or expected initial outcome differs from the manifest table
- **THEN** conformance tests fail and name the entry

### Requirement: Contract record layout
Runtime CSV files SHALL use the contract §6 columns in order and the §8.1 layout: UTF-8, comma delimiter, RFC 4180 quoting, a header row, CRLF record endings, one row per invoice or PO line with header fields repeated, and a blank cell for a missing value.

#### Scenario: Two-line invoice
- **WHEN** a case has two invoice lines
- **THEN** its invoice CSV has two rows sharing `source_invoice_record_id` and repeated header values, and record 1 is the header row

### Requirement: Canonical valid values and preserved invalid raw text
Valid numeric values SHALL be emitted in the contract §5.1 lexical form within the §5.5 capacities, or as the exact authored raw text where a scenario requires redundant trailing zeros. A scenario's intentionally malformed, excess-precision, negative, unsupported, missing, conflicting, or repeated input SHALL appear byte-for-byte as authored and SHALL never be normalized, rounded, or corrected.

#### Scenario: Malformed and excess-precision inputs
- **WHEN** DC66, DC52, and DC53 are generated
- **THEN** the CSV cells contain `1,000` (quoted), `40.0001`, and `33.33335` exactly

#### Scenario: Missing tax
- **WHEN** DC64 is generated
- **THEN** its `tax` cells are blank, never `0` or `0.00`

### Requirement: Clean records are internally consistent
For every cell the catalogue marks as clean, the generator SHALL construct a stated line amount equal to quantity × unit price, rounded `ROUND_HALF_UP` to 2 places per line. It SHALL also construct an invoice total equal to the sum of stated line amounts plus tax plus shipping minus discount, using exact decimal arithmetic. This constructs consistent data; it SHALL NOT evaluate any check or derive a label.

#### Scenario: Clean invoice construction
- **WHEN** DC01 is generated
- **THEN** each stated line amount and the invoice total satisfy the contract §11 rounding rule exactly

### Requirement: Linked reference relationships
Generated references SHALL realize exactly the relationships the catalogue declares:

- invoice supplier, PO, and PO-line references;
- each PO's supplier;
- each receipt line's supplier, PO line, item, and unit;
- shared PO lines and receipts within declared families.

Families SHALL share no supplier, PO, receipt, or invoice number unless the catalogue declares the sharing.

#### Scenario: Shared PO line
- **WHEN** DC08 and DC09 are generated
- **THEN** both reference the same PO line, and no other family references that PO

#### Scenario: Declared receipt totals
- **WHEN** DC02 is generated
- **THEN** its PO line has two receipt lines of 30 and 20 units with matching supplier, item, and unit

### Requirement: Distinct ingestion identities
Each batch SHALL have an ordered ingestion plan listing occurrences in submission order. Each occurrence SHALL have an opaque occurrence key that is unique within the dataset, and an ordered file list whose document keys are opaque and unique within the occurrence. Keys SHALL be 1–256 characters, exclude U+0000, and encode no plan ID, scenario, family, split, or expected result. DC69 SHALL be a separate occurrence marked for AS10, not part of the initial composition.

#### Scenario: Ordered file list
- **WHEN** an occurrence contains an invoice CSV and reference CSVs
- **THEN** the plan lists each file once, in submission order, with its own document key, file name, media type, byte length, and SHA-256

#### Scenario: Late occurrence
- **WHEN** the DB1 ingestion plan is read
- **THEN** DC69's occurrence is separate, ordered after the initial occurrences, and flagged as introduced by AS10

### Requirement: Build and mount isolation
The generator package and generated output SHALL be excluded from every service image build context and Compose mount, and tests SHALL check the actual Dockerfiles, Docker ignore files, and Compose build and volume definitions. Render sources SHALL carry only document content and necessary layout metadata, and SHALL NOT be submitted wholesale to runtime or model inputs. Deployment-level runtime enforcement SHALL remain with xSyncrAI-019.

#### Scenario: Root build context
- **WHEN** the backend image is built with the repository root as context
- **THEN** its Docker ignore allowlist admits neither `synthetic/` nor `output/`, and no COPY instruction names them

### Requirement: Transcribed action plans
The generator SHALL emit action-step inputs and expected states transcribed from the manifest, and SHALL NOT execute replays, reruns, or decisions.

#### Scenario: Replay plan
- **WHEN** `evaluation/action-steps.json` is read
- **THEN** it lists Q1–Q6 with their steps and transcribed expectations, and no execution result

### Requirement: Separated output trees
Generation SHALL write three trees under the chosen output directory:

- `runtime/` holds source inputs and ingestion plans, safe to submit;
- `render/` holds structured sources for xSyncrAI-018;
- `evaluation/` holds expected labels, the plan-ID mapping, the identifier registry, and action-step inputs.

Nothing outside `evaluation/` SHALL contain plan IDs, family or batch IDs, expected values, outcomes, check results, or recipe names.

#### Scenario: Runtime leakage scan
- **WHEN** every file under `runtime/` and `render/` is scanned
- **THEN** no plan ID pattern (`DC`, `DF`, `DB`, `AS`, `AT`, `FC`, `H`), outcome or check-result vocabulary, or recipe name occurs

### Requirement: Authored expected labels
Expected labels SHALL be transcribed from the catalogue and manifest. A label generator SHALL NOT run reconciliation, matching, coverage, duplicate, or outcome rules to decide an expected result. Each case's label SHALL record its plan ID, family, batch, split, paths, layout, and dataset version.

#### Scenario: Price mismatch label
- **WHEN** DC03's labels are generated
- **THEN** its `unit_price_vs_po` failure and `awaiting_review` outcome come from its catalogue entry, not from comparing generated prices

### Requirement: Field and link labels
For each case, labels SHALL include every §6.1 field's expected value or `unknown` with its §5.4 classification and codes. They SHALL also include CSV-path provenance targets (`occurrence_key`, `document_key`, `record_number` counting the header as 1, `column`, and `text_raw`), and the expected supplier, PO, and PO-line links with their confirmation basis.

#### Scenario: Missing field target
- **WHEN** DC65's labels are generated
- **THEN** `invoice_date` has expected value `unknown`, classification missing, and expected provenance `absent`

### Requirement: Fail-closed check inventory
Each CSV-path case SHALL have an explicit observation for every check in a fixed inventory: the §10.2 checks at invoice scope, each line's scope, and each shared PO line of the batch, chosen by scope only. Each SHALL come from an authored result or a named template listing every check it covers. A missing, unknown, or duplicate observation SHALL fail generation; absence SHALL never become `pass`.

#### Scenario: Missing observation
- **WHEN** a case omits an expected result for `po_line_link` on one line
- **THEN** generation fails and names the case, line, and check

#### Scenario: Clean case labels
- **WHEN** DC01's labels are generated
- **THEN** every inventory check carries its explicit `pass` from the named clean templates, no issue is listed, and the initial outcome is `auto_cleared`

### Requirement: Issue and outcome labels
For each case, labels SHALL include authored expected issues with category, code, and line or null, and the initial outcome from the manifest. Reference-data issues SHALL be labeled at batch scope, and each SHALL identify the affected receipt rows with cited cells, the affected PO lines and cases, and the dependent checks it blocks. Generation SHALL fail if a blocked check is labeled completed for the PO line or any affected case.

#### Scenario: Reference key conflict
- **WHEN** DB14 is generated
- **THEN** its batch labels record `reference_key_conflict` on the conflicting receipt line, cite both conflicting rows, name PO line P35/1 and case DC35 as affected and `receipt_coverage` as blocked, and DC35's coverage is `unable_to_evaluate` as authored

#### Scenario: Reference relationship conflict
- **WHEN** DB20 is generated
- **THEN** its batch labels record `reference_relationship_conflict` on DC63's receipt line, cite the disagreeing receipt and PO-line supplier cells, name PO line P63/1 and case DC63 as affected and `receipt_coverage` as blocked, and the conflicting receipt does not contribute to coverage

### Requirement: Independent expected oracle
For CSV-path cases, labels SHALL include authored compared values and required source targets for completed price, quantity, and arithmetic observations, and the discrepancy metrics contract §11.3 and §12.2 define. Compared values carry `exact` and `display`. Arithmetic helpers MAY construct valid inputs and verify authored values, but SHALL NOT decide a result, exception, or outcome, and no rule engine SHALL supply expected answers.

#### Scenario: B12 metrics
- **WHEN** DC10's labels are generated
- **THEN** price variance 300.00, unsupported quantity value 1050.00, and invoice value 6300.00 appear as authored and unsummed, and a test verifies their arithmetic

#### Scenario: Authored value inconsistency
- **WHEN** an authored compared value disagrees with the arithmetic of its cited inputs
- **THEN** verification fails rather than replacing the authored value

### Requirement: Pending rendering handoffs
Labels for PDF and email evidence SHALL mark provenance whose locations depend on rendering as `pending_render`, owned by xSyncrAI-018. That covers PDF pages and boxes, email offsets, controlled-extractor outputs, and checks on PDF-only cases. Labels SHALL NOT invent locations or claim complete provenance. The parts of the contract §16 label schema left downstream SHALL be listed in the dataset metadata.

#### Scenario: Supplier notice citation
- **WHEN** DC04's labels are generated
- **THEN** the pricing-notice citation target is `pending_render` with owner xSyncrAI-018, and no offsets are given

#### Scenario: Unsupported unit labels
- **WHEN** DC62's labels are generated
- **THEN** `unit_compatibility` is `fail` with an unsupported issue, price and coverage checks are `unable_to_evaluate`, and `po_line_link` is `pass`, as authored

### Requirement: Pending entries are provisional handoffs
A `pending_render` entry SHALL be a handoff only and SHALL NOT carry a result, value, cell, or compared figure. `pending_render` provenance on a field that a rendered document intentionally omits SHALL be provisional. Once rendered, that field's expected value SHALL be `unknown` and its provenance `absent`, as on the CSV path. Rendering SHALL NOT reopen settled business rules, check results, issues, or outcomes.

#### Scenario: Intentionally absent field on a PDF-only case
- **WHEN** DC38's omitted `po_number` is labeled before rendering
- **THEN** its expected value is `unknown`, its class is missing, and its provenance is a provisional `pending_render` handoff that becomes `absent` once 018 renders the document, without changing any settled business rule

### Requirement: Identifier registry
Generation SHALL write an evaluation-only registry of every generated supplier, PO, receipt, and invoice number and every occurrence and document key. A later held-out generator can then prove disjointness from the published development values.

#### Scenario: Registry completeness
- **WHEN** the registry is compared with all runtime files
- **THEN** every business identifier and key in the runtime files appears in it exactly once per kind

### Requirement: Synthetic values only
All generated names, addresses, email domains, and identifiers SHALL come from committed synthetic vocabularies and `.example` domains. No real company, person, address, or production data SHALL be used.

#### Scenario: Email domain
- **WHEN** supplier records are generated
- **THEN** every `email_domain` ends in `.example`

### Requirement: Generation command line
`generate` SHALL write the selected dataset to an empty or new directory, by default its version folder under the Git-ignored `output/synthetic/`, refusing a non-empty one. `verify` SHALL compare a directory with that dataset's golden digests without writing. `describe` SHALL print counts and version metadata without labels. `--dataset` SHALL accept only `v0.1`, the default, and `v0.2`. Each run SHALL record dataset and generator versions, catalogue digest, and seed ID in `dataset.json`.

#### Scenario: Non-empty target
- **WHEN** `generate` targets a directory that already contains files
- **THEN** it exits non-zero without writing

#### Scenario: Verification mismatch
- **WHEN** a generated file is edited and `verify` runs
- **THEN** it exits non-zero and names the changed file

#### Scenario: Unknown dataset
- **WHEN** `--dataset` names any other value, including a held-out version
- **THEN** the command exits non-zero without writing
