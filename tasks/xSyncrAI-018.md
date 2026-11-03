# xSyncrAI-018 — Generate invoice PDFs and supplier emails

| Field | Value |
| --- | --- |
| Status | Done (development renderer; independent review and human visual review passed November 3, 2026 at commit `2a7490c`) |
| Phase / scope | Phase 2 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner / estimate | Unassigned / Unestimated |
| Dependencies | xSyncrAI-017 (Done; `main` at `a9df0c0`) |
| OpenSpec change | [`render-fixture-documents`](../openspec/changes/archive/2026-11-03-render-fixture-documents/proposal.md) (archived November 3, 2026; 23/23 tasks) |

## Objective

Render the 017 development sources into the supported invoice PDFs, dated EML messages, DC69's supporting PDF, and FC01. Provide ingestion plans, controlled-extractor test inputs, and expected extraction values and source locations, and complete 017's `pending_render` labels honestly. [Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-018--generate-invoice-pdfs-and-supplier-emails) is maintained from JSON.

## Approved decisions (November 3, 2026)

The user approved the plan with revisions. Details are in the [design](../openspec/changes/archive/2026-11-03-render-fixture-documents/design.md) and [requirements](../openspec/changes/archive/2026-11-03-render-fixture-documents/specs/synthetic-fixture-rendering/spec.md), which were updated before coding.

- **Dependencies (R1):** ReportLab and pdfplumber run in a separate locked synthetic environment. The 017 generator stays standard-library only, and no service lock changes.
- **Ingestion timing (R4).** Existing replay semantics are preserved:
  - The DC04 notice and the AS04 internal email are DB1 initial evidence, and AS04 stays resolution-only.
  - DC69's supporting PDF arrives in the AS10 occurrence with its invoice, and AS12 adds no ingestion.
  - FC01 is part of DB20's initial ingestion.
  - Each invoice PDF is its own occurrence.
  - Supplemented plans are separate, and 017 bytes don't change.
  - Supporting and evidence documents declare roles and expect no invoice case, with a handoff to intake (022/024).
- **Three truths (R9, R10).** The printed source, the injected extractor output, and the expected downstream labels are recorded separately.
  - DC16's source target cites the printed PO number; the injected value is its `0`→`O` misread. The contract's illustrative `PO-1045` / `PO-1O45` are replaced by seeded values with the same relation.
  - Controlled outputs carry no cited text or expected answers.
- **Reproducibility and visual review (R12, R13):** the run records Python, package, renderer, and font versions and assets. Drift and defects are reported separately, and visual review is recorded apart from the automated image checks.

## Implementation (November 3, 2026)

- **Renderer:** [`synthetic/render/`](../synthetic/README.md#document-renderer-xsyncrai-018). It verifies 017 output against its golden digests before reading it, and writes 91 files to the Git-ignored `output/synthetic/v0.1/development-render/`.
- **Documents:**
  - 18 invoice PDFs: 15 real-provider and 3 controlled; P1 and P2; one page; text layer; invariant metadata.
  - DC69's supporting PDF (layout S1).
  - 2 EML messages, each ingested in the CSV and PDF runs.
  - FC01's TXT file.
- **Plans:**
  - Supplemented DB1 and DB20 CSV plans keep 017 keys and file entries in order and append evidence.
  - PDF plans exist for DB1–DB3 (real provider) and DB4/DB16 (controlled; 017's reference occurrence is reused unchanged).
- **Labels:**
  - 15 PDF-path labels and 3 DB1–DB3 PO-line files equal 017's except for provenance and citations.
  - The DC04 CSV label is completed with the notice span.
  - Controlled-path expectations for DC16, DC38, DC39, DB4, and DB16 are authored in [`pdf_controlled.json`](../synthetic/render/catalog/v0.1/development/pdf_controlled.json) from contract §10.2 and §12.3–§12.6 only, independent of 048, and built with 017's fail-closed builder.
  - `ledger.json` resolves all 84 017 `pending_render` entries: 82 completed and 2 `absent` (DC38's omitted PO number and PO line). None is left pending.
- **Controlled-path expectations for review:**
  - **DC16:** `po_link` `unable_to_evaluate` (`missing_po`), because the injected PO is not in the snapshot. Its unverified extracted item gives the candidate set {P16/1}, where its 12 units are potential demand. P16/1 coverage and ceiling `pass` (0 + 12 ≤ 12); DC16's own coverage is `unable_to_evaluate`.
  - **DC38:** no PO, so `missing_po`. Its unverified extracted item cannot narrow the set, so the candidate set is all of S38's PO lines {P39/1} (unlike CSV E1, which gets the empty set). Its 8 units are potential demand.
  - **DC39:** confirmed 10 plus potential 8 exceeds 10 received and 10 ordered, so coverage and ceiling are `unable_to_evaluate` (§12.4 step 4; AT18). Everything else passes.
  - All three are `awaiting_review`, as in the manifest, and DC16 is tagged `recovery_control` (AT31).
- **Not done:** held-out generation, live extraction providers, adapters, rule execution, and replays.

## Visual inspection (November 3, 2026): agent inspection only

This is agent visual inspection, not human visual review. It was performed by the implementing assistant (Claude), who viewed images from `python -m synthetic.render inspect` (pypdfium2 at 144 dpi). The automated ink, margin, and overlap checks run separately and are not counted as this review. Human visual review followed separately and was approved (see [Review and archive](#review-and-archive)).

| Image viewed | Size | Observed |
| --- | --- | --- |
| DC13 (P1, two lines) | Full page | Both lines under `Line, PO Line, Item, Qty, Unit, Unit Price, Amount`; header block top-left; totals bottom-right; nothing clipped or overlapping |
| DC06 (P2, missing quantity) | Full page | P2 labels (`Bill #`, `Dated`, `Purchase Order Ref`, `Vendor Code`) in the right column; empty Qty cell; totals block bottom-left with P2 labels |
| DC14 (P2, missing PO) | Full page | `Purchase Order Ref` row and PO Line cell omitted, with no placeholder |
| DC38 (P1, controlled, missing PO) | Full page | `PO Number:` row omitted and PO Line cell empty; item, quantity, and amounts printed |
| DC16 (P1, controlled) | Full page | The printed PO number is the true value `PO-02574`; the injected misread appears nowhere in the document |
| DC39 (P2, controlled) | Full page | All header fields and the confirmed line printed |
| Supporting PDF (AS12 evidence) | Full page | One line of source text with the corrected invoice number; no invoice layout |
| Contact sheet, all 19 pages | Thumbnails | Consistent P1/P2 placement. DC07's total (230.00) differs visibly from its subtotal (200.00). DC08 and DC09 look identical, and their rasters are byte-identical. DC15 omits `Supplier ID:` |

Cosmetic observation: P2 `Price` and `PO Line` sit close together (about 10 pt), but remain legible. No change was made.

## Verification

Recorded November 3, 2026 (uncommitted, branch `plan/xsyncrai-018-render-documents`):

| Check | Result |
| --- | --- |
| `git fetch`; `main` fast-forwarded with `--ff-only` | `main` at `a9df0c0`; branch created from it |
| Environment | `poetry lock` and `poetry install --no-root` with Python 3.13.18 succeeded, and `poetry check --lock` passed. Resolved: reportlab 4.4.10, pdfplumber 0.11.10, pdfminer.six 20260107, pypdfium2 5.14.0, Pillow 13.0.0, charset-normalizer 3.5.2. `synthetic/.venv` is Git-ignored, and no service lock changed |
| 017 preservation | `backend/.venv/bin/python -m pytest synthetic/tests`: 113 passed. 017 `verify`: 200 files match. A bare `python3.13 -I` import of `synthetic.build` succeeds. Render tests assert that 017 bytes and golden are unchanged, and that the 017 core imports only the standard library |
| `synthetic/.venv/bin/python -m pytest synthetic/tests synthetic/render/tests` | 186 passed (113 + 73) |
| `ruff check` / `ruff format --check` on `synthetic/` | Clean |
| Generation | `generate` wrote 91 files; a second `generate` refused the non-empty target (exit 2); a rerun and a run under a different time zone, locale, and hash seed were byte-identical |
| Text layer (pdfplumber) | All 19 PDFs: one page, Letter, no images or rotation, fixed metadata, printable ASCII only. All 325 targets found within tolerance (0.5 pt horizontal, 1.0 pt vertical; calibration in the README). Omitted labels and cells absent. Shifted-box and false-omission mutations fail |
| Citation validation | 901 targets (806 PDF, 68 CSV, 27 EML). CSV and EML targets resolve `supported` with the 2.0.0 `citation_outcome` (backend environment, subprocess); PDF locations validate as 2.0.0 `EvidenceReference`. Corrupted CSV and EML targets return `text_mismatch` |
| Label consistency | PDF-path and completed CSV labels have semantic projections equal to 017's. Controlled labels keep 017's identity, outcomes, and field truth. Omitting an overlay check fails generation, and the overlay cannot target completed batches. The ledger pointer set equals a fresh scan (84) |
| Raster checks (pypdfium2) | Ink in every target box, clean 36 pt margins; an undrawn-value mutation fails |
| Leakage | 58 runtime and controlled files (raw and decoded PDF text, metadata, EML, TXT, plans, outputs) contain no plan IDs, layout names, label vocabulary, or seed; a planted plan ID in PDF metadata is detected |
| Reproducibility tiers | Golden written with `golden --write` after the other checks passed: 65 tier-1 and 26 tier-2 files. `verify` passes. With a simulated foreign fingerprint, tier-2 differences are reported as `toolchain_drift` with no defects. An altered invoice PDF is a defect on both the same and a foreign fingerprint; an altered label is a tier-1 defect |
| Handoff completeness | Each of the seven `handoff-018.json` requirements and the three 017 `downstream` items assigned to 018 maps to a named test |
| `openspec validate render-fixture-documents --strict`; `openspec validate --all --strict` | Valid; 18 passed, 0 failed |
| `scripts/render_backlog.py --check`, `git diff --check`, trailing-whitespace scan of new files, local link check | Matches; clean; clean; 38 links, 0 issues |

## Review preparation (November 3, 2026)

- **Scope committed:** the renderer, the authored controlled-path catalogue, the font-metric asset, tests, `synthetic/pyproject.toml`, `poetry.toml`, and `poetry.lock`, the render golden, OpenSpec planning, documentation, and tracking. Not committed: generated datasets, PDFs, images, `synthetic/.venv`, and caches, which are all Git-ignored.
- **017 preservation:** the 017 generator, catalogue, tests, and golden digests are identical to `main`, and 017 `verify` matches all 200 files.
- **Reproduced from scratch:** 017 `generate` and `verify`, then render `generate` and `verify` into fresh directories. The result is byte-identical to the default output; the suites (186 passed), ruff, OpenSpec, the backlog check, and the diff check all pass.
- **Review bundle (outside Git):** `output/review/xsyncrai-018/`, Git-ignored. It holds the 19-page contact sheet, representative full-page images, and a manifest with image digests and the reviewed commit.
- **Review gate:** resolved by the independent review below.

Limitations:

- The visual inspection section is the assistant's own inspection; the human visual review is recorded separately below.
- PDF byte reproducibility is guaranteed only on the recorded fingerprint.
- The citation tests need `backend/.venv`.
- Pillow 13.0.0 and pypdfium2 5.14.0 resolved as recent transitive releases (October 2026), and are pinned by the lock.

## Review and archive

- **Human visual review (November 3, 2026):** Hao Huynh inspected the contact sheet and the individual page images of the review bundle and approved the human visual review at commit [`2a7490c`](https://github.com/xSyncrAI/planning/commit/2a7490c8b5825f5e460b7329ce0c0390a2402372).
- **Independent review evidence (reviewer's environment, commit `2a7490c`):**
  - Independent generation and verification passed.
  - 901 source-citation comparisons had zero mismatches.
  - 181 tests passed, 3 toolchain-dependent assertions failed because the review environment differs from the recorded toolchain, and 2 backend-dependent tests were not run. **This is not an independent 186/186 pass.**
- **Implementer's evidence, kept separate:** 186 tests passed in the locked synthetic environment on the recorded fingerprint (Python 3.13.18, reportlab 4.4.10), as recorded under Verification. The reviewer identified the three failures as toolchain-dependent. The tier-2 boundary (design R13) pins PDF bytes only to the recorded fingerprint.
- **Controlled-path expectations (code and artifact review):** Codex explicitly reviewed the authored expectations for DC16, DC38, DC39, DB4, and DB16 in `pdf_controlled.json` at commit `2a7490c`, and found them consistent with the approved rules (contract §10.2 and §12.3–§12.6; design R9). This was a code and artifact review, separate from Hao Huynh's human visual approval.
- **Scope of Done:** the development renderer and its documents, plans, controlled-extractor test inputs, targets, completed labels, and checks, meeting the backlog acceptance for 018. Not implemented: held-out material (019), adapters and intake classification (022/024), rule execution (048), live extraction providers, and replay execution. 017's generator, catalogue, generated bytes, and golden digests are unchanged.
- **Archive:** [`2026-11-03-render-fixture-documents`](../openspec/changes/archive/2026-11-03-render-fixture-documents/proposal.md), with 23/23 tasks. Its delta spec was synced as the new maintained [synthetic-fixture-rendering](../openspec/specs/synthetic-fixture-rendering/spec.md) specification (25 requirements, strict validation passing). Archived artifact links were deepened by one level to resolve from the archive. Archiving itself did not merge into `main`, and 019 was not started.
