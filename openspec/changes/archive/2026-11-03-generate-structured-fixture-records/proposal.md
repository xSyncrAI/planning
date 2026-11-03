# Proposal

## Why

[xSyncrAI-017](../../../../tasks/xSyncrAI-017.md) must turn the reviewed [fixture contract v0.1](../../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md) and [manifest](../../../../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md) into concrete, reproducible synthetic records. PDF and email rendering (018), held-out sealing (019), adapters (024), and rules (048) all need the same linked suppliers, purchase orders, receipts, and invoices. Backlog acceptance: *"Seeded generator creates reproducible suppliers, POs, receipts, invoice lines, clean cases, and controlled exception cases using synthetic values only."*

## What Changes

- **Generator package.** A stdlib-only Python 3.13 package at the repository root, `synthetic/`. It imports no runtime service code, and no service imports it.
- **Development scenario catalogue.** One declarative data file per development batch (DB1–DB20). It authors every business-significant value for the 69 development cases (quantities, prices, receipts, malformed raw text) from the manifest and the contract's worked examples. The seed drives only non-semantic values: opaque keys, identifiers, synthetic names and addresses, and dates.
- **Deterministic output.** A fixed development seed and a hash-derived value stream, with no wall clock, locale, or stdlib PRNG algorithm dependence. Canonical CSV and JSON produce byte-identical output for the same seed, generator version, and catalogue. Committed golden digests pin it.
- **Separated output trees.**
  - `runtime/`: CSV-path source inputs and ordered ingestion plans; no plan IDs or labels.
  - `evaluation/`: expected labels, plan-ID mapping, identifier registry, and action-step inputs.
  - `render/`: structured invoice and email sources for 018.
- **Expected labels authored, not computed.** Identity, field values and classifications with CSV provenance targets, links, issues, check results, and initial outcomes are transcribed from the recipes and manifest. No reconciliation rule is evaluated to produce an answer.
- **CLI.** `python -m synthetic generate`, `verify`, and `describe`. There is no held-out option.
- **Tests.** Reproducibility, seed sensitivity and independence, manifest conformance, relationship integrity, contract value rules, ingestion identity, leakage, and held-out absence.

## Capabilities

### New Capabilities

- `synthetic-fixture-generation`: seeded, reproducible generation of development fixture records, runtime inputs, and expected labels under the fixture contract, with output separation and held-out exclusion.

### Modified Capabilities

None. The maintained `synthetic-fixture-inputs`, `synthetic-fixture-expectations`, and `synthetic-dataset-evaluation` specifications already define the rules the output must satisfy. This change consumes them without altering them.

## Impact

- **New:** `synthetic/` (package, catalogue, golden digests, tests, README), and generated output under the Git-ignored `output/synthetic/`.
- **Documentation:** the task record and index for 017; links from the fixture manifest to the generator once delivered.
- **Unchanged:** contract and manifest rules, services, migrations, HTTP releases, and the backlog acceptance. 017 stays To Do until implementation starts.
- **Downstream:** 018 renders PDFs and emails from `render/`. 019 seals labels and generates held-out data with its own uncommitted seed. 020 adds adversarial cases. 021 seeds the database. 024 and 026 consume runtime inputs. 048 executes rules against the labels.
