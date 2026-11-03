# Proposal

## Why

[xSyncrAI-018](../../../../tasks/xSyncrAI-018.md) must turn the structured sources that [xSyncrAI-017](../../../../tasks/xSyncrAI-017.md) left under `render/` into the documents the PDF and email paths ingest. Today no invoice PDF, EML, supporting document, or FC01 file exists. The 017 labels mark every PDF location, email offset, and controlled-extractor-dependent result `pending_render`, so the 15 real-provider PDF runs, the 3 controlled runs, the DC04 notice citation, and replays Q1, Q2, Q4, and Q6 have no inputs or complete expectations. Backlog acceptance: *"Render supported synthetic invoice layouts and dated emails from structured fixtures with source locations and known extraction targets."*

## What Changes

- **Renderer stage.** A `synthetic.render` subpackage reads 017 output only after it verifies it against the 017 golden digests. 017's catalogue, generator, labels, runtime files, and golden digests stay byte-identical.
- **Documents.** The 18 invoice PDFs in P1/P2 layouts of contract §8.2:
  - one page, text layer, deterministic metadata, standard fonts, no images;
  - intentionally missing fields omitted;
  - DC09 written as the same bytes as DC08.

  Also rendered: the DC04 supplier notice and AS04 internal procurement email as RFC 5322 EML, DC69's supporting document, and FC01's plain-text file.
- **Ingestion plans for the new documents.** Opaque keys for PDF-run occurrences, plus email, supporting-document, and FC01 occurrences, ordered under the 008 2.0.0 mapping. 017's plans are reused or supplemented, never rewritten.
- **Controlled-extractor outputs** for DC16, DC38, and DC39. They are declared test inputs kept in their own tree, carrying only values and locations a real extractor would return, and they are excluded from real-extraction quality evaluation.
- **Honest label completion.** A ledger resolves every 017 `pending_render` entry as completed, `absent` (intentionally omitted field), or still pending with a named owner. It has three parts:
  - PDF-path labels, with page, text, and box targets and with citations remapped to PDF-run documents. Their results, issues, links, outcomes, and compared values must equal 017's.
  - Authored expectations for the three PDF-only cases and DB4/DB16 PO lines, under 017's fail-closed inventory.
  - EML body and header targets for the notice citation and action-step evidence.
- **Verification.** Text-layer and box checks with an independent PDF parser, automated rasterized inspection plus a recorded manual review, and validation of every CSV and EML target with the 008 2.0.0 citation semantics. Also handoff completeness, leakage, preservation, and a tiered reproducibility check.
- **Pinned toolchain.** A locked Poetry environment for the renderer and its verifiers. The 017 generator stays standard-library only.

## Capabilities

### New Capabilities

- `synthetic-fixture-rendering`: rendering 017 fixture sources into supported invoice PDFs, EML messages, the supporting document, and the TXT control. Also covers their ingestion plans, controlled-extractor test inputs, expected extraction values and source locations, completion of `pending_render` labels, and the reproducibility boundary.

### Modified Capabilities

None. The maintained `synthetic-fixture-inputs`, `synthetic-fixture-expectations`, `synthetic-dataset-evaluation`, and `synthetic-fixture-generation` specifications already define the layouts, provenance, recovery-suite, isolation, and handoff rules. This change satisfies them without altering them.

## Impact

- **New:** `synthetic/render/` (renderer, overlay catalogue, verifiers, tests), Poetry metadata and lock for the synthetic environment, render golden digests, and Git-ignored output under `output/synthetic/v0.1/development-render/`.
- **Dependencies:** a PDF writer, an independent PDF text parser, and a rasterizer, all pinned in the synthetic environment only. No service dependency or image changes.
- **Documentation:** the task record and index for 018, the backlog status, the generator README, and a manifest link once delivered.
- **Unchanged:** contract and manifest rules, 016 business rules, 017 inputs, labels, and golden digests, services, migrations, and HTTP releases. Out of scope: held-out generation (019), adversarial cases (020), adapters (024), reconciliation rules (048), and replay execution.
