# Tasks

The plan was approved with revisions on November 2, 2026 (design Open Questions).

## 1. Decisions and package scaffold

- [x] 1.1 Record the approved decisions, the revisions, and the replay-harness follow-up proposal (design D15) in `tasks/xSyncrAI-017.md`. Move 017 to In Progress in the backlog JSON, regenerated Markdown, task record, and index. Verify with `python3 scripts/render_backlog.py --check` that only 017 changed.
- [x] 1.2 Create `synthetic/` with `__init__.py` (generator version), `__main__.py`, a ruff/pytest `pyproject.toml` like `localdev/`, and `README.md`. Verify that the package imports with Python 3.13 and only the standard library.
- [x] 1.3 Implement the hash-derived value stream (design D3) and canonical CSV and JSON writers (D6). Verify with unit tests: values are fixed for a known seed and path; paths are independent; CSV uses CRLF, minimal quoting, and §6 column order; JSON is sorted, LF-terminated, and holds decimals only as strings.

## 2. Catalogue

- [x] 2.1 Implement the catalogue loader and validator: batch files, references, cells, constraints, templates, the explicit check inventory (design D7), and action-step and assertion transcriptions. Commit the development seed and the `.example`-only vocabularies. Verify that the loader rejects unknown fields, floats, held-out entries, unknown templates, out-of-inventory overrides, and missing or duplicate observations.
- [x] 2.2 Author DB1–DB4 (DC01–DC16, DC69), with compared values, contributing receipts, participants, and the D16 metrics. Verify with the manifest conformance test and oracle arithmetic for these batches.
- [x] 2.3 Author DB5–DB18 (DC17–DC45) using the contract §12.7 numbers and §13 scopes. Verify with conformance, oracle arithmetic, and relationship tests for shared PO lines, candidates, and declared receipts.
- [x] 2.4 Author DB19–DB20 (DC46–DC68) using the contract §5 and §11 tables, including verbatim raw inputs. Verify the raw-value tests and oracle arithmetic.
- [x] 2.5 Transcribe AS01–AS16, Q1–Q6, the affected-case table, and AT01–AT38 from the manifest, and add the inputs the steps need. Verify that the transcription equals the manifest table cells exactly.

## 3. Generation

- [x] 3.1 Generate reference and invoice records and CSV-path runtime files, with constructed clean amounts (design D8), verbatim raw text, and the D13 constraints. Verify the value-rule, CSV-layout, relationship, and seed-invariant tests under three seeds.
- [x] 3.2 Generate opaque identities and ordered ingestion plans (design D4–D5), including DC69's separate AS10 occurrence. Verify the identity tests: keys unique, NUL-free, and 1–256 characters; digests match file bytes; file lists are ordered.
- [x] 3.3 Write `render/` documents (PDF-run invoices, controlled-extraction specs, the DC04 notice, the AS04 email, the DC69 supporting document, and FC01's message), carrying content and layout metadata only, plus a handoff requirements file for 018. Verify with the leakage scan and a completeness check.
- [x] 3.4 Write `evaluation/`: fail-closed labels (D7), the oracle (D8), `pending_render` entries, the plan map, the registry, action steps, and assertions. Verify label completeness (including deletion tests), registry completeness, AT23 and AT03 consistency, and manifest outcome conformance (13/55).

## 4. CLI, reproducibility, isolation, and documentation

- [x] 4.1 Implement `generate`, `verify`, `describe`, and `golden --write` (design D10). Verify with CLI tests: a non-empty target fails without writing; an edited file makes `verify` name it.
- [x] 4.2 Commit golden digests through the explicit `golden --write` command. Add reproducibility tests: two runs are byte-identical; the time zone and locale are irrelevant; other seeds change identifiers but not authored values, labels, or counts; editing one case leaves other cases' path-derived values unchanged. Verify that `verify` passes on fresh output.
- [x] 4.3 Add isolation tests: no service source imports `synthetic`; no held-out entries exist; the leakage scan passes; output is Git-ignored; and Dockerfiles, Docker ignore files, and Compose contexts and volumes cannot include `synthetic/` or `output/` (design D14). Verify with pytest.
- [x] 4.4 Document usage, layout, versioning, label conventions (D16), §16 downstream parts, the 018 handoff, and the 019 boundary in `synthetic/README.md`. Link it from the manifest and the task record, and record verification. Verify with ruff, pytest, strict OpenSpec validation, the backlog check, local link checks, and `git diff --check`.

## 5. Review preparation

- [x] 5.1 Make the DC35/DC63 batch findings name the affected references, PO lines, cases, and blocked checks, and fail closed on disagreement. Pin the distinct treatments of repeated PO-line mapping and repeated line numbers. Resolve links, citations, and targets under each tested seed, separately from the semantic comparison. Require `pending_render` entries to be handoffs only. Verify with pytest, ruff, `golden --write` after the other checks, strict OpenSpec validation, and the backlog check.

## Workflow follow-up

- Story-owner review of the catalogue, labels, and D16 conventions before Done.
- 018 consumes `render/` under the handoff requirements; 019 builds held-out generation, sealing, and deployment isolation.
- Assign the proposed replay-evaluation harness (design D15).
- Archive after review; commit and push only when requested.
