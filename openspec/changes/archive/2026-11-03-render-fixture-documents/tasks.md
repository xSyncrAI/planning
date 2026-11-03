# Tasks

The user approved the plan with revisions on November 3, 2026 (design R1, R4, R9, R10, R12, R13). Planning artifacts were updated before coding.

## 1. Start, environment, and scaffold

- [x] 1.1 Move xSyncrAI-018 to In Progress in the backlog JSON, regenerated Markdown, task record, and index. Verify with `python3 scripts/render_backlog.py --check` that only 018 changed.
- [x] 1.2 Convert `synthetic/pyproject.toml` to a Poetry 2 project (`package-mode = false`, Python 3.13, in-project `.venv`) with `render`, `verify`, and `dev` groups pinned as in design R1, and commit `poetry.lock`. Verify that `poetry install` succeeds, `poetry check --lock` passes, `synthetic/.venv` is Git-ignored, and the 017 suite still passes with `backend/.venv/bin/python -m pytest synthetic/tests`.
- [x] 1.3 Create `synthetic/render/` (`__init__.py` with the renderer version, `__main__.py`, `tests/`) and a stdlib-only import test for 017 modules. Verify that the test fails if a 017 module imports a third-party package, and that `python -m synthetic.render --help` lists `generate`, `verify`, `describe`, `inspect`, and `golden`.

## 2. Source verification, keys, and plans

- [x] 2.1 Implement source loading that runs the 017 golden verification first and refuses held-out or unverified input. Verify with tests that an edited 017 file aborts with its name and no output, and that 017 `verify` still passes after a full render.
- [x] 2.2 Implement new occurrence keys from the 017 value stream on `render/...` paths, use `render_ref` as the document key, and use neutral file names (design R3). Verify that keys are opaque, NUL-free, 1–256 characters, and unique against the 017 registry.
- [x] 2.3 Implement the ingestion plans of design R4: supplemented DB1 and DB20 CSV plans, PDF real-provider plans for DB1–DB3, and controlled plans for DB4 and DB16, with byte lengths and SHA-256, plus document roles and `handoff-intake.json`. Verify that:
  - 017 occurrence keys and file entries keep their order, with evidence appended after them;
  - E04 and E10 are in DB1's initial occurrence, D69 is in the AS10 occurrence after DC69's invoice CSV, and FC01 is in DB20's initial occurrence;
  - AS04 and AS12 add no ingestion, and reference CSV copies are byte-equal to 017's;
  - DC08 and DC09 keep distinct keys, no real-provider plan names a controlled output, and only invoice documents expect cases.

## 3. Documents

- [x] 3.1 Commit the layout table (P1, P2, S1) and the Helvetica width table, and implement box computation (design R5). Verify against reportlab `stringWidth` for every printed string, and check that overflow and non-ASCII input fail generation.
- [x] 3.2 Render invoice PDFs with reportlab in invariant mode, uncompressed, with fixed metadata (design R6). Omit missing fields as specified, and write DC09 as DC08's bytes after an equality check. Verify one page, Letter size, no images or rotation, at most five lines, the metadata values, DC08/DC09 digest equality, and that DC06, DC14, and DC38 print no placeholder or omitted label.
- [x] 3.3 Render E04 and E10 as EML and FC01 as TXT without a library (design R7). Verify with the stdlib `email` parser that each header occurs once with its source value, the decoded LF-canonical body equals the source, the bytes use CRLF, and FC01 carries no targets.
- [x] 3.4 Render DC69's supporting document with layout S1. Verify that the corrected invoice number occurs once on page 1 of the text layer.

## 4. Targets, controlled outputs, and labels

- [x] 4.1 Emit PDF field targets (page, text, normalized text, box) and EML targets (body spans, whole-value headers) to `evaluation/targets.json`, plus the AS04, AS05, and AS12 evidence targets to `step-evidence.json`. Verify value-only boxes, `absent` for omitted fields, and the DC04 price span text.
- [x] 4.2 Emit controlled-extractor outputs for DC16, DC38, and DC39 to `controlled/` and the injected record to `evaluation/injected.json` (design R9, R10). Verify that:
  - outputs carry only value, page, and boxes for printed fields;
  - DC16 differs only by the injected PO value at the printed field's location, and its source target still cites the printed text;
  - no `text_raw`, link, candidate, result, issue, or outcome key appears.
- [x] 4.3 Produce PDF-path labels for the 15 real-provider cases and DB1–DB3 PO lines, plus the completed DC04 CSV label (design R8). Verify that the semantic projection equals 017's for every case and that each citation resolves to the PDF run's documents.
- [x] 4.4 Author DC16, DC38, DC39, DB4, and DB16 expectations in `pdf_controlled.json` against contract §10 and §12.5–§12.6, and build them with 017's fail-closed builder (design R9). Verify that omitting a check fails, outcomes match the manifest, AT18 holds for DC39, and DC16 is tagged for the recovery suite (AT31). Record the authored results for review in the task record.
- [x] 4.5 Write the pending-render ledger. Verify that its pointer set equals a fresh scan of 017 `pending_render` entries, that each entry is `completed`, `absent`, or pending with an owner, and that no settled 017 value changed.

## 5. Verification tooling

- [x] 5.1 Validate citations (design R11): export CSV and EML targets as 2.0.0 citation cases and run the 2.0.0 `citation_outcome` in the backend environment through a subprocess. Validate all locations against the 2.0.0 schemas. Verify that a deliberately corrupted target fails and is named.
- [x] 5.2 Verify the text layer with pdfplumber: each target's text lies within its box within the tolerance, and omitted fields are absent. Calibrate the tolerance and record it in the README. Verify that a shifted box fails.
- [x] 5.3 Implement rasterized checks and `inspect` (design R12). Verify that ink-in-box, margin, and overlap checks pass, and that a target with an undrawn value fails. Then view the rendered images listed in R12 and record who viewed which images and what was observed. The automated checks do not count as that review.
- [x] 5.4 Add the leakage scan for the render `runtime/` and `controlled/` trees (design R14). Verify with a planted plan ID in PDF metadata that the scan fails.
- [x] 5.5 Map each `handoff-018.json` requirement and each 017 downstream item assigned to 018 to a named test. Verify that the completeness test fails when a mapping is removed.

## 6. Reproducibility, documentation, and integration

- [x] 6.1 Implement `verify` tiers and `golden --write` with the fingerprint (Python, locked packages, renderer, font assets; design R13), and commit `synthetic/golden/v0.1-development-render.json`. Verify:
  - a byte-identical rerun, time-zone and locale independence, and DC08/DC09 equality;
  - with a simulated foreign fingerprint, PDF differences reported as `toolchain_drift` while tier 1 and the semantic checks pass;
  - an altered PDF reported as a content defect rather than drift.
- [x] 6.2 Document setup, commands, layout, tiers, tolerances, the 019 and 024 boundaries, and the supporting-document format in `synthetic/README.md`, and correct its stale 017 test count. Link the README from the manifest and task record. Verify that the documented commands run as written and that local links resolve.
- [x] 6.3 Run the integration checks: ruff and pytest for `synthetic/` and `synthetic/render/`, 017 `verify`, render `generate` then `verify`, `openspec validate render-fixture-documents --strict`, the backlog check, local link checks, and `git diff --check`. Record the results in `tasks/xSyncrAI-018.md`.

## Workflow follow-up

- Independent review of the documents, labels, PDF-only expectations, and reproducibility evidence before Done.
- Archive with the xSyncrAI archive workflow after review. Commit and push only when requested.
- 019 seals labels and generates held-out documents with its own seed; 024 builds the CSV and EML adapters; 048 executes rules against these labels.
