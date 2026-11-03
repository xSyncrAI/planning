# Design

## Context

See proposal.md for motivation and [the spec](specs/synthetic-fixture-rendering/spec.md) for requirements. This section records only the current state that shapes the approach.

- **Sources.** 017 writes `render/<batch token>/documents.json` for DB1, DB2, DB3, DB4, DB16, and DB20.
  - Invoice sources carry `render_ref`, `layout`, a header and lines that omit missing fields, `identical_to` (DC09 → DC08), and `controlled_extraction` (`faithful` for DC38 and DC39; `misread` for DC16 with `extracted_value`).
  - Message sources are the DC04 notice E04 (`eml`), the AS04 procurement email E10 (`eml`), DC69's supporting document D69 (`document`), and FC01 (`txt`). EML and TXT sources carry headers and an RFC 5322 `Date`.
- **Keys.** Each `render_ref` is an opaque key. For invoice PDFs, `evaluation/plan-map.json` registers it under its batch's `documents` with `render_for`; for messages, under `messages` with batch, message, and step. None is in an occurrence yet, and none is in the 017 identifier registry.
- **Occurrences.** DB4 and DB16 have one 017 occurrence holding only reference CSVs. In DB1–DB3, the 017 occurrence also holds `invoices.csv`, so a PDF run cannot reuse it.
- **Completion set.** The 017 `pending_render` entries are:
  - 15 `pdf_real` provenance statuses;
  - DC16, DC38, and DC39 fields, links, issues, checks, and provenance status;
  - DB4 and DB16 PO lines;
  - DC04's notice citation.

  Action-step evidence for AS04 (E10), AS05 (DC16's PDF field), and AS12 (D69) also needs targets.
- **Handoff gaps.** `handoff-018.json` lists seven requirements. It does not cover the `document` kind (D69), PDF-run ingestion, or who authors the PDF-only expectations; this design settles them.
- **2.0.0 contract.** Release 2.0.0 defines CSV and EML citation semantics with executable examples (`backend/src/contracts/check.py`, `citation_outcome`). For PDF it defines only the `PdfLocation` schema (page and optional boxes), so 018 supplies the PDF resolution check itself.
- **Environment.** 017 is stdlib-only and runs under any Python 3.13. Services use Poetry 2 with in-project environments and locks, and no environment currently provides a PDF library.

## Goals / Non-Goals

**Goals:**

- The smallest renderer that produces the declared documents and complete, honest labels, verified by tools independent of the writer.
- A stated reproducibility boundary: exact where we control every byte, semantic where a third-party writer is involved.

**Non-Goals:**

- Executing replays, rules, adapters, or extraction providers; scoring a real provider.
- Fonts, layouts, or document types beyond contract §8 and the declared supporting document.
- Making PDF bytes identical across uncontrolled toolchains.
- Changing 017 output or golden digests, or any 016 rule.

## Decisions

### R1. Package and pinned environment (approved November 3, 2026)

- **Package:** a `synthetic/render/` subpackage. `synthetic/pyproject.toml` becomes a Poetry 2 project (`package-mode = false`, Python `>=3.13,<3.14`, in-project `.venv`, already Git-ignored) with a committed `poetry.lock`.
- **Dependency groups, exact pins:**
  - `render`: `reportlab==4.4.10` (BSD; February 2026). It pulls Pillow and charset-normalizer.
  - `verify`: `pdfplumber==0.11.10` (MIT; June 2026). It pins `pdfminer.six==20260107` and pulls `pypdfium2>=5.9` and `Pillow>=12.2`. pypdfium2 is the rasterizer, so it needs no separate group; the lock fixes its version.
  - `dev`: pytest and ruff, matching the service ranges.
- **Approval conditions:** the pins must resolve on Python 3.13 in this separate, locked environment, 017 must stay runnable with the standard library alone, and no service lock changes.
- **017 stays stdlib-only.** A test asserts that `synthetic/*.py` outside `render/` imports only the standard library, and the 017 commands still run with any Python 3.13.
- **Alternatives:**
  - A stdlib-only, hand-written PDF writer. It has no writer dependency and gives byte control on every toolchain, but we would own xref and object correctness; held in reserve if reportlab's invariant output proves unstable.
  - reportlab 5.x: a new major; 5.1.0 is 12 days old.
  - PyMuPDF: AGPL.
  - Installing into `backend/.venv`: it is a service environment.

### R2. A separate, verified rendering stage

- **Reading:** `python -m synthetic.render generate` first runs the 017 golden verification on its source (default `output/synthetic/v0.1/development/`) and refuses on any mismatch.
- **Writing:** it writes to an empty `output/synthetic/v0.1/development-render/`.
- **017 code reuse:** 017 code is imported read-only (the value stream, writers, label builder); no 017 file changes.
- **Alternative:** extend the 017 generator to drop `pending_render`. Rejected: it would change reviewed 017 labels and golden digests.

```
render-dataset.json            versions, 017 source digests, overlay digest, counts, conventions (tier 1)
toolchain.json                 Python, locked packages, renderer, font assets (tier 2)
handoff-intake.json            intake classification requirements for 022/024; names no documents
runtime/<token>/plans/{csv,pdf}.json                       ordered ingestion plans (csv = supplemented 017 plan)
runtime/<token>/<occurrence-key>/<file>                    PDFs, EML, TXT, reference CSV copies
controlled/<token>/<document-key>.json                     controlled-extractor outputs (test inputs)
evaluation/labels/{csv,pdf_real,pdf_controlled}/<case>.json, batches/{pdf_real,pdf_controlled}/<batch>.json
evaluation/ledger.json, targets.json, injected.json, step-evidence.json, plan-map.json, registry.json
```

### R3. Keys and file names

- **Document keys:** each rendered document uses its 017 `render_ref` as its document key.
- **New occurrence keys** come from the 017 value stream under the development seed with new `render/...` paths, and must be unique against the 017 registry.
- **File names** are neutral: `invoice.pdf`, `message-1.eml` and `message-2.eml` (two emails share one occurrence), `document.pdf`, `statement.txt`. Reference CSVs keep their 017 names and bytes.

### R4. Ingestion plans (approved with revisions, November 3, 2026)

Existing replay semantics are preserved. Evidence joins the ingestion that already exists for its moment, so no step gains an unrecorded ingestion or context change.

| Run | Occurrences in order |
| --- | --- |
| DB1 CSV (supplements 017) | 017 O1 with its four CSVs, then **E04** and **E10** appended (initial evidence, before initial analyses); 017 O2 (AS10) with DC69's invoice CSV, then **D69** appended |
| DB20 CSV (supplements 017) | 017 O1 with **FC01** appended |
| DB1 PDF, real provider | Initial occurrence: 017 reference CSV bytes, then E04 and E10; then one occurrence per invoice PDF in case order (13) |
| DB2, DB3 PDF, real provider | Initial occurrence with reference CSVs; one invoice-PDF occurrence |
| DB4, DB16 PDF, controlled | 017 O1 unchanged; one occurrence per invoice PDF |

- **Steps stay as recorded.** AS04 cites already available evidence (E10) and remains a resolution-only step. AS12 corrects the invoice number from the D69 PDF that arrived with AS10. Neither step adds an ingestion.
- **Supplemented plans** are separate files in the render tree. Each keeps 017's occurrence key, document keys, and file entries in their original order and appends evidence files at the end. Existing document positions, and therefore every 017 CSV citation, stay valid.
  - A supplemented occurrence supersedes the 017 entry with the same key only within its own plan. The harness uses exactly one plan per runtime batch, because submitting both under one key would be a changed payload (`idempotency_conflict`).
  - 017 output bytes do not change.
- **One occurrence per PDF** makes DC08 and DC09 two occurrences (AT05) with distinct keys while their bytes are equal.
- **Roles (spec "Supporting and evidence document roles").** The render plan map records each document's role: `invoice_document`, `email_evidence`, `supporting_evidence`, `unsupported_control`, or `reference_data`.
  - Labels state that D69, E04, E10, and FC01 create no invoice case.
  - `handoff-intake.json` states the classification requirement for 022 and 024 without naming documents, so runtime receives no labels.

### R5. PDF layout and metrics

- **Page and fonts:** US Letter (612 × 792 pt), Helvetica and Helvetica-Bold (standard fonts, not embedded), with fixed coordinates per layout in a committed layout table (P1, P2, and S1 for the supporting document).
- **Printing:**
  - Values print as their 017 source text.
  - Amounts are right-aligned in their columns.
  - A missing header field omits its label row; a missing line field leaves its cell empty.
- **Rendering checks:** generation fails if any value would overflow its column or contains characters outside printable ASCII.
- **Expected boxes:**
  - Computed from a committed Helvetica core-font width table, with ascender 718 and descender −207 per 1000.
  - Formula: `[x, baseline − 0.718·size, x + width, baseline + 0.207·size]`, in top-left coordinates.
  - A test cross-checks the widths against reportlab's `stringWidth` for every printed string, so labels never depend on the writer's version.
- **Tolerance:** pdfplumber character boxes must match within 0.5 pt horizontally and 1.0 pt vertically.
  - Calibration over all 325 PDF targets: x edges and bottoms matched exactly, and tops were 0.675–0.825 pt higher, because pdfminer uses the em box.
  - Changing the tolerances needs review.

### R6. Deterministic PDF bytes

- **Writer settings:** reportlab invariant mode, uncompressed page streams (reviewable and scannable), and fixed info: Title `Invoice` or `Document`, Producer and Creator `Document renderer <version>`, invariant dates (`D:20000101000000+00'00'`), and a content-derived `/ID`.
- **No variable metadata:** Author, Subject, and Keywords are written as empty strings because ReportLab always emits them. There is no XMP. ReportLab's generator comment lines remain; they name the library, not the host.
- **Duplicate pair:** DC09 is the DC08 bytes written again, after its source header and lines are checked equal. This holds on any toolchain.

### R7. EML and TXT without a library

- **Construction:** EML bytes are assembled directly, without `email.generator`, whose output depends on its policy.
- **Header order:** `From`, `To`, `Date`, `Subject`, `Message-ID`, then `MIME-Version: 1.0`, `Content-Type: text/plain; charset="utf-8"`, and `Content-Transfer-Encoding: 7bit`. The body must be ASCII, otherwise generation fails.
- **Line endings:** CRLF, with a CRLF after the body, so the canonical body is the source body plus one `\n`. Offsets are unaffected.
- **FC01:** `Header: value` lines, a blank line, and the body, with LF line endings and a trailing newline.
- **Verification:** the stdlib `email` parser checks the result independently.

### R8. Label completion

- **PDF-path labels** (`labels/pdf_real/`) are 017 labels with three substitutions:
  - field provenance becomes PDF targets, or `absent` for missing fields;
  - invoice-side citations become PDF targets;
  - reference-side citations become cells of the PDF run's reference CSV, with the same record numbers because the bytes are equal.

  The DB1–DB3 PO-line labels get the same treatment.
- **Semantic check:** a test projects both labels onto values, classes, results, codes, compared values, metrics, links, issues, and outcomes, and requires equality.
- **DC04 CSV label:** a completed `labels/csv/DC04.json` replaces only the notice citation.
- **Ledger:** `ledger.json` records each 017 pending entry by file and JSON pointer, with its resolution. A test compares the ledger's pointer set with a fresh scan of 017 output.

### R9. PDF-only expectations (approved with revisions, November 3, 2026)

- **Three separate truths.** Evaluation records three things separately:
  - **Source truth:** values printed in the document, as field labels and source targets whose cited text is the printed text.
  - **Injected output:** the controlled extractor's declared values, recorded in `evaluation/injected.json` with field, injected value, and the source target location.
  - **Expected downstream:** links, checks, issues, PO-line labels, and outcomes, which describe correct processing of the injected output.
- **DC16.** The source target is the printed PO number; the injected value is its declared misread. The seeded identifiers replace the contract's illustrative `PO-1045` / `PO-1O45`, keeping the same `0`→`O` relation. The citation location is the real field, and its cited text stays the printed value; source truth is never rewritten to make the injected value look supported.
- **Authoring.**
  - The expectations are authored in `synthetic/render/catalog/v0.1/development/pdf_controlled.json` from contract §10.2, §12.3–§12.6, and §13 alone. No rule engine is used, and nothing comes from 048.
  - They are built with 017's fail-closed builder on a catalogue copy in which only DB4 and DB16 lose their `pending_render` flags and gain these entries.
  - A transient CSV rendition of the three invoices gives the builder citation slots, which are remapped to PDF targets. It is never published.
  - The completed 017 expectations of every other case are untouched; pending entries had no result to copy.
- **Derived expectations** (reviewed against 016 cases DC17/DC18, DC36/DC37, AT18, and AT31):
  - **DC16:**
    - Its supplier is confirmed exactly, and its PO number is the injected value, which is not in the snapshot. `po_link` is `unable_to_evaluate` (`missing_po`), and its line link checks are `unable_to_evaluate`.
    - The item code is extracted, not verified, so the candidate set is all of the supplier's PO lines (P16/1). Twelve units of potential demand against 12 received and 12 ordered gives `pass` on P16/1, while DC16's own coverage is `unable_to_evaluate`.
    - Arithmetic and duplicate checks `pass`; outcome `awaiting_review`.
  - **DC38:**
    - No PO is printed, so `po_link` is `unable_to_evaluate` (`missing_po`).
    - The extracted item is unverified, so the candidate set is all of supplier S38's PO lines (P39/1), not the empty set the CSV-verified E1 case gets. Eight units become potential demand on P39/1.
    - Outcome `awaiting_review`.
  - **DC39:**
    - Confirmed link to P39/1: 10 units confirmed plus 8 potential, against 10 received and 10 ordered.
    - Coverage and ceiling are therefore `unable_to_evaluate` (§12.4 step 4; AT18). All other checks `pass`; outcome `awaiting_review`.

### R10. Controlled-extractor outputs

- **Shape:** `controlled/<token>/<document-key>.json` holds `fields` and `lines` with `value`, `page`, and `bboxes` only, and only for fields present in the document. It deliberately carries no `text_raw`: runtime derives cited text from the source, so an injected value is never paired with fabricated support.
- **Modes:** faithful mode copies document values. Misread mode (DC16) replaces only the declared field's value, located at that printed field.
- **Use:** only the controlled run plans reference these files. Evaluation tags DC16, DC38, and DC39 `recovery_control` and excludes them from real-provider extraction-quality denominators.

### R11. Citation validation

- **CSV and EML targets:** exported as cases in the 2.0.0 `citations.json` format (source text, location, `text_raw`, expected `supported`). They are checked by calling `citation_outcome` from the 2.0.0 checker in the backend environment through a subprocess, so neither package imports the other.
- **Schemas:** every location is also validated against the 2.0.0 `CsvLocation`, `EmlLocation`, and `PdfLocation` schemas.
- **PDF targets:** resolved independently with pdfplumber, by text on page 1 within the tolerance box.

### R12. Visual inspection

- **Automated:** pypdfium2 rasterizes each page at 144 dpi. Every expected box (inflated by 1 pt) must contain ink, the 36 pt margin band must stay clean, and computed text boxes must not intersect. These checks are regression tests, not visual review.
- **Visual review:** `python -m synthetic.render inspect --out DIR` writes PNG pages and a contact sheet (not committed). The rendered images are viewed for:
  - both layouts;
  - the two-line invoice (DC13);
  - omitted fields (DC06 quantity, DC14 and DC38 PO);
  - the controlled cases (DC16, DC38, DC39);
  - the DC08/DC09 pair;
  - the supporting PDF.

  The task record states who viewed which images and what they saw. Independent human review remains part of the review gate.

### R13. Reproducibility tiers (approved with revisions, November 3, 2026)

| Tier | Files | Guarantee |
| --- | --- | --- |
| 1 | EML, TXT, reference CSV copies, controlled outputs, labels, ledger, targets, plan map, registry | Byte-identical on any supported toolchain (Python 3.13); golden-pinned |
| 2 | PDFs and the plans that embed their digests | Byte-identical for the recorded fingerprint |

- **Fingerprint:** recorded in `render-dataset.json` and the golden. It covers:
  - the Python version;
  - every locked package version (from the installed distributions);
  - the renderer version;
  - the font assets: standard-14 Helvetica and Helvetica-Bold, not embedded, with the SHA-256 of the committed metric table.
- **Determinism controls:** render order is fixed (batches, then cases in catalogue order, then messages), and PDF metadata is fixed (R6).
- **Verification:** `verify` compares tier 1 exactly. Tier 2 is compared exactly when the fingerprint matches.
- **Drift handling:** if the fingerprint differs, `verify` reports `toolchain_drift` per PDF. It then runs the semantic checks: page geometry, metadata, text-layer targets, omissions, and the DC08/DC09 equality. A failure there is a content defect, reported separately from drift.

### R14. Isolation

- **Scope:** the 017 leakage scan extends to `runtime/` and `controlled/` of the render tree: raw and decoded PDF text, EML, TXT, and plans.
- **Forbidden tokens:** plan, family, batch, step, and message IDs (for example `E04`), scenario names, `P1` and `P2` as layout names, label vocabulary, and the seed.
- **Build contexts:** the existing tests already exclude `synthetic/` and `output/`. A test adds `synthetic/.venv` to the ignored paths.

### R15. Tests and commands

- **Commands:** `python -m synthetic.render generate | verify | describe | inspect | golden --write`, and `pytest synthetic/render/tests`.
- **Test groups:** source verification and preservation; inventory; layouts and omissions; metadata; EML and TXT; plans and keys; controlled outputs and separation; targets and boxes; citation validation; text layer; visual checks; label equality and authored PDF-only labels; ledger; handoff completeness (each of the seven `handoff-018.json` requirements maps to a named test); leakage; reproducibility tiers.

## Risks / Trade-offs

- **[Writer drift changes PDF bytes]** → Tier 2 pinning with recorded fingerprint; labels never depend on writer output; semantic verification on every toolchain.
- **[Non-embedded standard fonts look different across viewers]** → The text layer is authoritative. Boxes come from the standard metrics, and visual checks use one pinned rasterizer.
- **[Parser box conventions differ from ours]** → Calibrated, recorded tolerance; boxes are localization diagnostics only (provenance scoring).
- **[Authored PDF-only expectations are wrong]** → Fail-closed inventory, manifest AT18/AT31 tests, and an explicit review step before 048 consumes them.
- **[Supplementing 017 CSV plans confuses consumers]** → Supplemented plans live only in the render tree, state their 017 source, and are tested to contain 017's occurrences unchanged.
- **[Subprocess call into the backend checker couples environments]** → It is test-only. It is skipped with a named failure if the backend environment is absent, and never mocked to pass.

## Migration Plan

Additive. No services, migrations, or 017 files change. Rollback removes `synthetic/render/`, the Poetry metadata, and the render golden.

## Open Questions

None. The user approved R1, R4, R9, and R13 with revisions, and the supporting-PDF format, on November 3, 2026.
