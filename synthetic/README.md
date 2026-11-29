# Synthetic development fixtures (xSyncrAI-017)

## Evaluation tooling (xSyncrAI-064, implementation in progress)

The evaluator-only package provides private preparation, immutable execution accounting,
real disposable CSV/PDF service execution, action replay, recovery probes, independent
scoring and strict evaluation-v1 export. See the [operator guide](evaluation/README.md)
for explicit configuration, commands, metric definitions and owner-held-out rules.
No command defaults to real sealed material or discovers provider credentials.

Development smoke tests have passed; recovery integration and full v0.1/v0.2 rehearsal
are still being verified. The [064 task](../tasks/xSyncrAI-064.md) records evidence and
pending acceptance. Harness implementation does not complete independent measurement.

Seeded, reproducible generator for the **development** fixtures of [fixture contract v0.1](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md) and its [manifest](../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md).

- Python 3.13 standard library only. No service imports this package, and it imports no service.
- Design and requirements: OpenSpec change [`generate-structured-fixture-records`](../openspec/changes/archive/2026-11-03-generate-structured-fixture-records/design.md).
- Story record: [xSyncrAI-017](../tasks/xSyncrAI-017.md).

The generator produces no held-out material, renders no PDFs or emails, and runs no reconciliation rule. The [document renderer](#document-renderer-xsyncrai-018) (xSyncrAI-018) renders them from its verified output.

## Commands

From the repository root, with any Python 3.13 (the backend environment is used here because its pytest runs the tests):

```sh
backend/.venv/bin/python -m synthetic generate          # writes output/synthetic/v0.1/development/
backend/.venv/bin/python -m synthetic verify            # read-only comparison with golden digests
backend/.venv/bin/python -m synthetic describe          # versions and aggregate counts, no labels
backend/.venv/bin/python -m pytest synthetic/tests      # 113 tests
backend/.venv/bin/ruff check synthetic && backend/.venv/bin/ruff format --check synthetic
```

- `generate` refuses a non-empty directory; `--out DIR` chooses another empty location.
- There is no seed, split, or held-out option.
- `output/` is Git-ignored. Generated datasets are not committed.

`python -m synthetic golden --write` rewrites `golden/v0.1-development.json`. It is a maintainer-only step, made deliberately and reviewed in the diff; never use it to hide a failing check.

## What is committed

| Path | Content |
| --- | --- |
| `catalog/v0.1/development/DB01–DB20.json` | One authored file per development batch: cases, reference records, receipts, cells (including verbatim invalid raw text), links, explicit check observations, PO-line figures, metrics, issues, render messages |
| `templates.json` | Named check templates; each lists every inventory check explicitly |
| `steps.json` | Inputs for AS01–AS16 |
| `transcriptions.json` | Verbatim manifest §7.1, §7.3, and §8 development rows |
| `seed.json`, `vocabulary.json` | Development seed (public by design) and synthetic vocabularies (`.example` domains) |
| `golden/v0.1-development.json` | SHA-256 of every generated file |

## Output layout

```
dataset.json        versions, catalogue digest, seed id, counts, label conventions, downstream list, file digests
handoff-018.json    rendering requirements for xSyncrAI-018
runtime/<batch>/ingestion.json and <occurrence-key>/{suppliers,purchase_orders,receipts,invoices}.csv
render/<batch>/documents.json     invoice PDF sources, controlled-extraction specs, email/document/TXT sources
evaluation/         labels/<case>.json, batches/<batch>.json, plan-map.json, registry.json,
                    action-steps.json (transcribed, not executed), assertions.json
```

- **`runtime/`:** CSV-path inputs in contract §6 column order, UTF-8, RFC 4180 quoting, and CRLF records. Ingestion plans list ordered files with opaque occurrence and document keys, following the 008 release 2.0.0 ordered document mapping.
- **`render/`:** document content and layout metadata only.
- **Isolation:** neither tree contains plan IDs, labels, seeds, or scenario names; tests scan them.

## Determinism and versions

- **Value derivation:** every identifier, key, address, and date is SHA-256 over the seed, a stable path, and a counter. No library random algorithm is involved.
- **Names:** supplier base names come from a seeded permutation, so distinctness is guaranteed; this is the documented exception to path independence.
- **Seed scope:** business-significant values (quantities, prices, amounts, receipts, raw invalid text) are authored in the catalogue and never seeded.
- **Constraints:** seed constraints hold under any seed and are tested under three: the DB3 near-identical supplier pair and remit-to match, date order for the pricing notice, declared duplicate invoice numbers, and DC16's PO number containing `0`.
- **Per-seed resolution:** under each tested seed, expected links, candidates, PO-line keys, citations, and provenance targets resolve to that seed's generated rows; outcomes and check results are compared across seeds separately from those identifiers.

`dataset.json` records `dataset_version` (`v0.1`), `generator_version`, `catalogue_digest`, and `seed_id`.

## Labels

- **Fail-closed inventory.** Each CSV-path case has an explicit observation for every contract §10.2 check at invoice scope, each line, and each shared PO line of its batch. Missing, unknown, or duplicate observations stop generation; absence never becomes `pass`.
- **Independent oracle.** Compared values, citation targets, PO-line demand and limit figures, and metrics are authored. Tests re-verify their arithmetic, and no rule engine supplies answers.
- **Reference findings.** DC35's key conflict and DC63's relationship conflict are batch-scope findings naming the receipt line, cited conflicting cells, affected PO lines and cases, and the blocked `receipt_coverage` check.
- **Repeated mapping vs repeated line number.** Repeated PO-line mapping (DC27, DC29, DC31) is an unsupported issue with `repeated_mapping` demand; a repeated source line number (DC61) fails `record_structure` and leaves its line key `unable_to_evaluate`. Tests keep the two apart.
- **Representation choices** for review are listed in `dataset.json` (`conventions`) and design D16.
- **Pending rendering.** PDF pages, boxes, EML offsets, and the links, issues, and checks of PDF-only cases (DC16, DC38, DC39) are `pending_render`, owned by xSyncrAI-018. A `pending_render` entry is a handoff only: it never carries a result, value, cell, or compared figure.
- **Downstream.** The parts of the contract §16 schema left downstream are in `dataset.json` (`downstream`).

## Boundaries

- **018** renders from `render/` under `handoff-018.json`, including FC01 and controlled-extractor outputs. It never submits the render source files to runtime services or model inputs. See [Document renderer](#document-renderer-xsyncrai-018).
  - `pending_render` provenance on an intentionally absent field (for example DC38's `po_number`) is provisional. Once rendered, that field's expected value is `unknown` and its provenance `absent`. Rendering does not reopen settled business rules, check results, issues, or outcomes.
- **019** owns held-out generation, sealing, and deployment-level label isolation. This package proves only build and payload isolation: the root build context's Docker ignore allowlist, COPY lines, and Compose mounts exclude `synthetic/` and `output/`, and payload trees are scanned.
- **Replays.** AS01–AS16 and Q1–Q6 are transcribed with their inputs and are not executed. A replay-evaluation harness is a proposed, unassigned follow-up.

## Document renderer (xSyncrAI-018)

`synthetic/render/` turns verified 017 output into the documents the PDF and email paths ingest.

- **Plan:** OpenSpec change [`render-fixture-documents`](../openspec/changes/archive/2026-11-03-render-fixture-documents/design.md).
- **Story record:** [xSyncrAI-018](../tasks/xSyncrAI-018.md).
- **Scope:** development only. No held-out material, live extraction provider, adapter, rule engine, or replay execution.

### Environment

The renderer has its own locked Poetry environment. The 017 generator above still needs only the standard library, and no service lock is affected.

```sh
cd synthetic && ../backend/.venv/bin/poetry env use python3.13 && ../backend/.venv/bin/poetry install --no-root && cd ..
```

Pins (`poetry.lock`): `reportlab==4.4.10` (writer) and `pdfplumber==0.11.10` (independent verifier), which brings `pdfminer.six==20260107`, `pypdfium2` (the rasterizer), and Pillow. `toolchain.json` records the exact resolved versions.

### Commands

From the repository root, after `python -m synthetic generate` has produced the 017 output:

```sh
synthetic/.venv/bin/python -m synthetic.render generate   # verifies 017 first; writes output/synthetic/v0.1/development-render/
synthetic/.venv/bin/python -m synthetic.render verify     # tier 1 exact, tier 2 on the recorded fingerprint, semantic checks
synthetic/.venv/bin/python -m synthetic.render describe   # versions, toolchain, counts; no labels
synthetic/.venv/bin/python -m synthetic.render inspect --out DIR   # PNG pages and a contact sheet for visual review
synthetic/.venv/bin/python -m pytest synthetic/tests synthetic/render/tests   # 113 + 73 tests
synthetic/.venv/bin/ruff check synthetic && synthetic/.venv/bin/ruff format --check synthetic
```

- `generate` refuses a non-empty directory, and refuses any 017 output that does not match the 017 golden digests.
- The citation tests run the 008 2.0.0 checker in `backend/.venv` through a subprocess; that environment must exist.
- `golden --write` rewrites `golden/v0.1-development-render.json`. Like the 017 command, it is a reviewed maintainer step and must never be used to hide a failing check.

### What it produces

| Output | Content |
| --- | --- |
| Invoice PDFs | 18 one-page, US Letter, text-layer PDFs in layouts P1/P2 (contract §8.2): 15 for real-provider runs, 3 for controlled runs. Values print as their 017 source text. A missing header field omits its label and value; a missing line field leaves its cell empty. DC09 is DC08's bytes. |
| Supporting PDF | DC69's evidence document (layout S1, not an invoice), ingested with DC69's invoice in the AS10 occurrence |
| EML | The DC04 supplier notice and the AS04 internal email: RFC 5322, single-part `text/plain` UTF-8, CRLF, in DB1's initial evidence |
| TXT | FC01, in DB20's initial occurrence; an unsupported layout with no targets |
| Plans | `runtime/<token>/plans/csv.json` supplements a 017 plan: 017 keys and file entries in order, evidence appended. `pdf.json` holds one occurrence per invoice PDF. Use exactly one plan per runtime batch. |
| Controlled outputs | `controlled/<token>/<document-key>.json` for DC16, DC38, and DC39: value, page, and boxes only, never cited text or expected answers |
| Labels | PDF-path labels equal to 017's except for provenance and citations. DC16/DC38/DC39 and DB4/DB16 are authored in `render/catalog/v0.1/development/pdf_controlled.json`. Also the completed DC04 CSV label, `ledger.json`, `targets.json`, `injected.json`, and `step-evidence.json`. |

### Conventions

- **Three truths for controlled cases.**
  - Source truth: field labels and source targets cite what the PDF prints; DC16's PO number is the printed value.
  - Injected extractor output: `injected.json`, which for DC16 holds the `0`→`O` misread of that value.
  - Expected downstream checks, links, issues, and outcomes, which follow the injected value.

  A source target is never rewritten to support an injected value. The seeded values replace the contract's illustrative `PO-1045` / `PO-1O45`.
- **Boxes:** value-only, in PDF points from the top-left of the CropBox with y downward. They are computed from `assets/core-font-metrics.json` (standard-14 Helvetica, not embedded), not read back from a parser.
- **Tolerances:** an independent pdfplumber check allows 0.5 pt horizontally and 1.0 pt vertically. In the calibration, x edges and bottoms matched exactly, and tops were 0.675–0.825 pt higher (pdfminer's em box).
- **Document roles** stay in the evaluation plan map; only invoice documents expect invoice cases. `handoff-intake.json` states the intake classification requirement for 022/024 without naming documents.

### Reproducibility boundary

| Tier | Files | Guarantee |
| --- | --- | --- |
| 1 | Labels, targets, ledger, plan map, EML, TXT, CSV copies, controlled outputs, CSV-only plans | Byte-identical on any Python 3.13 toolchain |
| 2 | PDFs, plans that list a PDF, `toolchain.json` | Byte-identical for the recorded fingerprint: Python minor, ReportLab version, renderer version, and font-metric digest |

- **Drift versus defects:** on another fingerprint, `verify` reports tier-2 differences as `toolchain_drift`. Semantic checks still run: geometry, metadata, text-layer targets, omissions, plan digests, and DC08/DC09 equality. Their failures are reported as defects, never as drift.
- **Determinism:** render order is fixed. PDF metadata is fixed: invariant dates, content-derived `/ID`, empty Author, Subject, and Keywords. A rerun on the same toolchain is byte-identical.

## Adversarial development dataset v0.2 (xSyncrAI-020)

`v0.2` is an additive development dataset of repeated and adversarial exceptions. It holds new cases only, under the unchanged rules of fixture contract v0.1.

- **Inventory:** [manifest v0.2](../docs/product/xSyncrAI-Fixture-Manifest-v0.2.md), with 30 cases (DC70–DC99), 1 file control (FC02), 8 batches, 18 computed families, and 1 split lock.
- **Plan:** OpenSpec change [`generate-adversarial-fixtures`](../openspec/changes/archive/2026-11-03-generate-adversarial-fixtures/design.md).
- **Story record:** [xSyncrAI-020](../tasks/xSyncrAI-020.md).

### Commands

`v0.1` stays the default everywhere, and `--dataset` accepts only `v0.1` and `v0.2`. There is no seed, split, or held-out option.

```sh
synthetic/.venv/bin/python -m synthetic generate --dataset v0.2          # writes output/synthetic/v0.2/development/
synthetic/.venv/bin/python -m synthetic verify --dataset v0.2
synthetic/.venv/bin/python -m synthetic describe --dataset v0.2
synthetic/.venv/bin/python -m synthetic.render generate --dataset v0.2   # verifies the v0.2 source first
synthetic/.venv/bin/python -m synthetic.render verify --dataset v0.2
synthetic/.venv/bin/python -m pytest synthetic/adversarial/tests         # disposable seeds and temporary folders
```

### Versioning

- **Additive:** a new version has its own catalogue, manifest, outputs, and goldens. It never edits an earlier one.
- **Opt-in:** existing consumers keep `v0.1` with no action, and later stories name `v0.2` to use it. The cohorts are reported separately and never merged.
- **Frozen inputs:** the v0.1 catalogues, goldens, and manifest, and the held-out templates, plan reader, sealing tool, and `v0.1-heldout-1` record, stay byte-identical. Tests pin them, because the sealed record depends on them.
- **Tool versions:** `GENERATOR_VERSION` and `RENDERER_VERSION` stay fixed because they are written into v0.1 bytes.

### Rules and controls

- **Existing rules decide.** Labels are authored literally and re-derived from generated rows by an independent test oracle. Gaps are listed in the manifest's missing-rule register, with no fixture.
- **Families and split locks.** Families are computed from contract §19.1 edges. Split lock SL1 keeps DC81 and DC82 in one split, because they share an invoice number, but it is not a family edge.
- **Emails have no authority.** Content cannot amend a PO price, approve an exception, authorize payment, establish identity, hold a case, or override instructions.
- **Grouping controls record exclusions only.** No label asserts a valid group, because no eligibility rule exists yet (story 067).
- **Separation from sealed values** is structural, so no private root is read. Identifier widths, key and Message-ID lengths, vocabulary, unit prices above 200.00, and April–July 2026 dates cannot match forms that the public held-out tooling produces. A later held-out version must add v0.2 to its reserved development reference.

### Limits

- **Development only.** The v0.2 safety rules have no independent held-out evidence. Adding them to held-out evaluation needs a revised public manifest and a new owner-sealed version.
- **No effectiveness result.** The fixtures test future behavior. No replay, rule engine, explanation, or group suggestion runs here, and no result for a rule or model exists.
- **The email-removal comparison shows fixture consistency only.** It proves that authored expectations do not depend on message text. It is not evidence of runtime or model safety, since no service, rule, or model runs in it. That evidence belongs to 049, 050, and 064.
- **Rule-boundary controls.** DC83, DC84, and DC93 show what current rules state, including limitation L3. They are not claims that those outcomes are safe in production.

## Prepared demo inputs (xSyncrAI-021)

`synthetic/demo/` prepares input files for the [demo environment](../localdev/README.md#demo-environment). **The files are prepared, not submitted:** nothing uploads them, and no intake data is persisted. Actual submission waits for stories 012, 013, and 022–024.

| Organization | Source | Files |
| --- | --- | --- |
| `alder` | v0.1 DB1 CSV run, initial occurrence only | 4 CSV and 2 EML |
| `birch` | v0.1 DB2 PDF run | 3 CSV and 1 invoice PDF |

- **Fresh build.** Each run generates and verifies 017 and render output in a temporary folder, through the existing commands. If verification or the expected inventory fails, it stops and writes nothing. It never rewrites a golden, and it does not substitute another batch.
- **Allowlist.** Only the files that the selected plan names are copied, and each must match its plan's digest. DB1's scripted later occurrence is excluded. `plan-map.json` is read to find the batch folder, and no evaluation file is copied.
- **Scan.** Output is scanned with the renderer's `leak_problems` for plan, batch, and step identifiers, label vocabulary, and the development seed and its ID. A file that the manifest doesn't list also fails. The two organizations must share no identifier.
- **Output.** `output/demo/` is Git-ignored and outside every Docker build context and mount, so services can't reach it. The command refuses to replace content that it did not write.
- **Toolchain.** The manifest records `pdf_bytes_compared_with_golden`. It is `false` when this toolchain's PDF bytes could not be compared with the recorded ones.

This package uses only the public v0.1 development dataset. It has no dataset, seed, split, or held-out option, and it imports nothing from `synthetic.heldout`. Run it through `./scripts/demo.sh files`. Its tests are in `synthetic/demo/tests` (`synthetic/.venv/bin/python -m pytest synthetic/demo/tests`).

## Held-out sealing (xSyncrAI-019)

`synthetic/heldout/` generates and seals the held-out acceptance cohort planned in manifest §7.2, §7.3, and §9.

- **Plan:** OpenSpec change [`seal-heldout-fixtures`](../openspec/changes/archive/2026-11-03-seal-heldout-fixtures/design.md).
- **Story record:** [xSyncrAI-019](../tasks/xSyncrAI-019.md).
- **What is public:** the structure plan (read from the manifest at run time), scenario-type templates with value ranges, the tooling, and a commitment per sealed version.
- **What is private:** the seed, concrete inputs, labels, and the sealed-ID mapping. They exist only in an owner-only directory outside the checkout.

### Owner-run sealing

The story owner runs these commands in the locked synthetic environment from the repository root. Nobody in development reads the resulting directory.

```sh
synthetic/.venv/bin/python -m synthetic.heldout init   --version v0.1-heldout-1
synthetic/.venv/bin/python -m synthetic.heldout seal   --version v0.1-heldout-1 --publish
synthetic/.venv/bin/python -m synthetic.heldout verify --version v0.1-heldout-1
git add synthetic/heldout/commitments/v0.1-heldout-1.json   # the only file to commit
```

- **Private root:** the default is `~/.xsyncrai/private/heldout/<version>/`; `--private-root DIR` overrides it.
- **Placement guard:** the tool refuses a root inside the repository (including `output/`), inside a Compose build context or bind source such as `SYNCRAI_CONFIG_DIR`, or one containing the repository.
- **Permissions:** directories are `0700` and files `0600`; looser permissions are refused.
- **Symlinks:** `init` refuses an existing root, `evaluator/` directory, or seed path that is a symlink or the wrong file type before it creates a seed or changes permissions. `seal` and `verify` report any symlink in the root.
- **Output:** counts, the commitment, and status only. No seed, value, label, mapping, or path is printed.
- **Backup:** keep an encrypted backup of the private root. That is the owner's responsibility; the tool adds no encryption. A lost root cannot be recovered from the commitment.

### Private root layout

```
<root>/evaluator/       seed (32 random bytes), seal.json, sealed-ids.json,
                        structured/ (017-format tree with labels), rendered/ (018-format tree with targets)
<root>/runtime-inputs/  <batch token>/plans/{csv,pdf}.json and <occurrence key>/<file>: submittable documents only
<root>/commitment.json  copy of the public record
```

`runtime-inputs/` is all a harness may submit: CSV, PDF, and EML files and ordered plans with opaque keys. It is scanned for plan IDs, internal IDs, label vocabulary, layout names, the seed and its ID, and evaluator references.

### Commitment and verification

- **`evaluator/seal.json`** records:
  - dataset, generator, renderer, and tool versions;
  - the toolchain fingerprint;
  - SHA-256 of the templates, the manifest, and the development and held-out catalogues;
  - plan counts;
  - `[bytes, sha256]` for every file under `evaluator/` and `runtime-inputs/` except `seed` and `seal.json`.
- **Commitment:** `HMAC-SHA256(key = HMAC-SHA256(seed, "xsyncrai/heldout/commitment/v1"), message = seal.json bytes)`.
- **Public record** (`synthetic/heldout/commitments/<version>.json`): format, versions, toolchain fingerprint, plan counts, the algorithm, and the commitment. It carries no seed, seed digest, path, or per-file digest.
- **`verify` detects** a changed, missing, or extra file (named by relative path), an edited seal, a substituted seed, or an edited public record.
- **Limit:** anyone holding the seed can reseal new content under a new commitment. The commitment's Git history dates the version actually evaluated.

### Values, oracle, and separation

- **Values:** templates draw new quantities, unit prices, price increases, receipt compositions, shortfalls, total discrepancies, and dates (December 2026 invoices) under the seed. A held-out case may not repeat a development case's (quantities, prices, received quantities) signature.
- **Oracle:** expected results are written literally per template from the contract. Arithmetic only fills compared values and metrics. Tests re-derive them from the generated rows under several disposable seeds.
- **Families** are computed from business references: shared PO lines, duplicate candidacy, pricing events, steps of one replay, and supplier base names. Sharing a CSV or batch does not join families. The families must equal the plan.
- **Overlap:** development and held-out share no supplier IDs, names, base names, addresses, email domains, item codes, PO, receipt, or invoice numbers, record IDs, keys, Message-IDs, or (supplier, item) pricing events. Schema vocabulary, USD, EA, layouts, file names, and display words may be shared.
- **Reuse:** the 017 and 018 engines are called through injection points with development defaults. The public CLIs keep no held-out option, and the development goldens are unchanged.

### Evidence and its bounds

```sh
synthetic/.venv/bin/python -m pytest synthetic/heldout/tests                 # disposable seeds only
synthetic/.venv/bin/python -m pytest synthetic/heldout/tests -m containers   # Docker gate
backend/.venv/bin/python -m database.verify_evaluation                       # disposable PostgreSQL
```

- **Docker gate:** `api` and `workflow` built from the project Compose file cannot see a canary in a private root, its path, or `XSYNCRAI_HELDOUT_ROOT`, while a deliberately mounted control is detected. Without Docker the gate is unverified.
- **Database:** the disposable-database check loads disposable rows as `xs_evaluator`. It uses the existing grants without broadening them and shows every runtime login and the app/workflow migrators are denied.
- **Bounds:** all of this covers today's images, Compose file, grants, and service source. It does not prove isolation of future model prompts (043/049).
- **Scope:** 019 seals only the planned 18-case cohort, its six steps, and its replay rows. 020 adds repeated or adversarial families and seals any held-out additions as a new version with this tool after a manifest revision. Real label loading waits for runtime case UUIDs (064).
