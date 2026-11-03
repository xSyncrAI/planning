# Synthetic development fixtures (xSyncrAI-017)

Seeded, reproducible generator for the **development** fixtures of [fixture contract v0.1](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md) and its [manifest](../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md).

- Python 3.13 standard library only. No service imports this package, and it imports no service.
- Design and requirements: OpenSpec change [`generate-structured-fixture-records`](../openspec/changes/archive/2026-11-03-generate-structured-fixture-records/design.md).
- Story record: [xSyncrAI-017](../tasks/xSyncrAI-017.md).

It generates no held-out material, renders no PDFs or emails, and runs no reconciliation rule.

## Commands

From the repository root, with any Python 3.13 (the backend environment is used here because its pytest runs the tests):

```sh
backend/.venv/bin/python -m synthetic generate          # writes output/synthetic/v0.1/development/
backend/.venv/bin/python -m synthetic verify            # read-only comparison with golden digests
backend/.venv/bin/python -m synthetic describe          # versions and aggregate counts, no labels
backend/.venv/bin/python -m pytest synthetic/tests      # 88 tests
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

- **018** renders from `render/` under `handoff-018.json`, including FC01 and controlled-extractor outputs. It must never submit render files themselves to runtime services or model inputs.
  - `pending_render` provenance on an intentionally absent field (for example DC38's `po_number`) is provisional. Once rendered, that field's expected value is `unknown` and its provenance `absent`. Rendering does not reopen settled business rules, check results, issues, or outcomes.
- **019** owns held-out generation, sealing, and deployment-level label isolation. This package proves only build and payload isolation: the root build context's Docker ignore allowlist, COPY lines, and Compose mounts exclude `synthetic/` and `output/`, and payload trees are scanned.
- **Replays.** AS01–AS16 and Q1–Q6 are transcribed with their inputs and are not executed. A replay-evaluation harness is a proposed, unassigned follow-up.
