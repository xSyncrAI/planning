# Synthetic development fixtures (xSyncrAI-017)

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
