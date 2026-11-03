# Design

## Context

Observed sources, all reviewed and on `main` at `f79f626`:

- **Contract:** the [fixture contract v0.1](../../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md) defines types, value rules, record schemas (§6), identities and keys (§7), the CSV layout (§8.1), provenance (§9), checks (§10), rounding (§11), coverage (§12), duplicates (§13), outcomes (§14), labels (§16), and splits and isolation (§19).
- **Manifest:** the [manifest](../../../../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md) enumerates 69 development cases, 20 batches, 52 families, 16 action steps, 38 assertions, and one file control, plus the held-out structure plan.
- **Maintained specs:** `synthetic-fixture-inputs`, `synthetic-fixture-expectations`, and `synthetic-dataset-evaluation` restate those rules as requirements.
- **HTTP foundation 2.0.0:** intake identity is an opaque `idempotency_key` per occurrence, with an ordered file list. `IntakeOccurrence.document_ids` corresponds to that list by position. CSV `record` counts the header as 1. Keys exclude U+0000.
- **Repository conventions:** administrative tooling lives in root packages (`database/`, `localdev/`) with a ruff/pytest-only `pyproject.toml`, run with an existing service environment. `output/` is Git-ignored. No generator, adapter, or harness exists.

## Goals / Non-Goals

**Goals:**

- Reproducible development records and CSV-path runtime inputs for every development case and batch.
- Evaluation-only labels that downstream stories can test against without running reconciliation to obtain them.
- Clean separation of runtime inputs, render sources, and labels, preserving keys, families, and decimals.

**Non-Goals:**

- PDF, EML, and TXT rendering, PDF provenance targets, and controlled-extractor outputs (018).
- Held-out generation, sealing, seeds, and storage isolation (019). Adversarial and repeated sets (020). Database seeding and demo data (021).
- Adapters, intake, and citation validation (022–026); rule execution, compared-value metrics, and evaluation scoring (048, 039, 042); executing action-step replays.
- Changing any contract, manifest, or specification rule; executing replays (D15); runtime enforcement of label isolation (019).

## Decisions

### D1. Root package `synthetic/`, standard library only

A Python 3.13 package at the repository root, with a ruff/pytest `pyproject.toml` like `localdev/`. It runs with any Python 3.13; tests use the backend environment's pytest, as other root tooling does. It imports nothing from `backend/`, `agentic-workflow/`, or `frontend/`, and a test asserts that no service source imports `synthetic`.

Alternative: its own Poetry project. That isolates dependencies, but adds an environment for a dependency-free tool. Alternative: inside a service. Rejected, because runtime code must never reach labels (contract §19.4).

### D2. Declarative catalogue with authored business values

`synthetic/catalog/v0.1/development/` holds one JSON file per batch (DB1–DB20) plus `seed.json` and the vocabularies. Each case entry authors:

- plan ID, family, batch, paths, layout, and initial outcome;
- invoice lines with raw cell text where it matters, reference records, receipt lines, link intents, sharing declarations;
- non-passing checks with result and reason code, issues, and assertion references.

Business-significant values are written out, taken from the manifest and the contract's worked examples where given (for example B12: 60 × 105.0000 against PO 100.0000 with 50 received; DC02 receipts 30 + 20). Seeded randomness never chooses a value that can change a label. Alternative: per-scenario builder code. Rejected, because data is easier to review against the manifest and impossible to drift silently.

### D3. Hash-derived value stream

Each generated value is drawn from SHA-256 over the seed, a stable path such as `DB7/supplier/0/name`, and a counter. Integers come from rejection sampling, and choices index committed vocabularies. This is independent of `random` module algorithms, so it is stable across Python versions. It is also order-independent: editing one entry leaves other entries' values unchanged. The development seed is a committed 32-byte hex string. Development data is public by design; held-out seeds never enter the repository (019).

### D4. Opaque identities

Generated business identifiers use contract `id` characters with neutral prefixes (`SUP-`, `PO-`, `RCV-`, `INV-`) and seeded digits. Occurrence keys, document keys, `source_invoice_record_id` values, and batch directory tokens are 26-character lowercase base32 strings. They encode no plan ID, scenario, family, split, or result. Duplicate invoice numbers exist only where declared (DC08/DC09, DC43/DC44). Different families draw from disjoint generated values, and a test enforces uniqueness except for declared sharing.

### D5. Ingestion grouping and order

Each batch's CSV path has one initial occurrence. It contains `suppliers.csv`, `purchase_orders.csv`, `receipts.csv`, and `invoices.csv`, in that order, so the 2.0.0 ordered document mapping is exercised by every batch. DC69 is a second DB1 occurrence with its own `invoices.csv`, flagged for AS10. Batches whose cases are PDF-only (DB4, DB16) get reference-file occurrences only, and 018 adds their PDFs. `ingestion.json` lists, per occurrence, the occurrence key and the ordered files: document key, file name, media type, byte length, and SHA-256.

### D6. Output layout and encodings

```
output/synthetic/v0.1/development/      (default; Git-ignored)
  dataset.json                          versions, catalogue digest, seed id, counts, file digests
  runtime/<batch-token>/ingestion.json
  runtime/<batch-token>/<occurrence-key>/suppliers.csv | purchase_orders.csv | receipts.csv | invoices.csv
  render/<batch-token>/documents.json   structured invoices for PDF runs, email contents, layout P1/P2
  evaluation/labels/<plan-id>.json      one file per case
  evaluation/plan-map.json              DB/DC/FC ↔ batch token, occurrence key, document key, source record id
  evaluation/action-steps.json          AS01–AS16 inputs and transcribed expected states
  evaluation/assertions.json            AT01–AT38 transcribed and linked to cases and steps
  evaluation/registry.json              every generated identifier and key, by kind
```

- **CSV:** UTF-8 without a BOM, comma delimiter, RFC 4180 minimal quoting with `""` escapes, CRLF record endings, and a header row in contract §6 order.
- **JSON:** UTF-8, keys sorted, two-space indent, trailing LF. Decimals are strings, never JSON numbers.
- **Files:** written in sorted path order. No timestamps or host data anywhere.

### D7. Fail-closed labels from explicit inventories

**Inventory.** It comes from the contract §10.2 scope column alone:

- **Invoice:** `record_structure`, `required_fields`, `currency_supported`, `supplier_identity`, `po_link`, `duplicate_detection`, `invoice_total_arithmetic`.
- **Each line:** `required_fields`, `line_arithmetic`, `po_line_link`, `unit_compatibility`, `unit_price_vs_po`.
- **Each PO line in the batch's reference data:** `receipt_coverage`, `po_quantity_ceiling`.

Field validation (`input_validation`) is labeled per field (D16).

**Authoring.** Every inventory slot needs an explicit observation, either:

- an authored result; or
- a named template from `templates.json` that lists every check it covers, plus explicit overrides.

The generator expands templates and then requires exactly the inventory. A missing, unknown, or duplicate slot, an override outside the inventory, or an unknown template fails generation. Nothing is inferred from absence, and no rule decides membership or results.

**PDF-only cases.** For DC16, DC38, and DC39, every slot is explicitly `pending_render` (018).

### D8. Independent oracle and constructed inputs

- **Construction.** Clean lines and totals marked `construct` are computed with `decimal` under §11 to produce valid inputs. A constructed value's compared values echo the constructed input, which is construction, not judgment.
- **Exceptions.** Values the catalogue authors are written as authored, never recomputed. That covers DC07's total, DC36, DC47, and DC50 line amounts, demand and limit figures, and metrics.
- **Compared values (§16).** Shared PO-line observations author confirmed demand, potential demand, limit, contributing receipts, and participants. Line and total observations carry their inputs and the expected amount. Price observations carry both prices.
- **Display values.** Money uses 2 places with `ROUND_HALF_UP`; quantities and prices keep their exact strings.
- **Metrics.** Authored where §11.3 or §12.2 defines them (D16).
- **Verification.** Test helpers recompute only arithmetic (sums, products, rounding, differences) to check the authored numbers. They never evaluate §12.4 order, candidate sets, or duplicate scope, and never choose a result.

### D9. Versioning

| Field | Meaning | Changes when |
| --- | --- | --- |
| `dataset_version` | `v0.1`, the fixture contract version | Contract version changes |
| `generator_version` | Semantic version of `synthetic/` | Code changes output bytes (minor) or behavior (major) |
| `catalogue_digest` | SHA-256 of the canonical catalogue | Any catalogue edit |
| `seed_id` | SHA-256 prefix of the seed, never the held-out seed | Seed rotation |

Golden digests (`synthetic/golden/v0.1-development.json`) are rewritten only by an explicit `python -m synthetic golden --write` reviewed in the diff. `verify` never writes.

### D10. CLI

- `python -m synthetic generate [--out DIR]` refuses a non-empty `DIR` and writes the tree from D6.
- `python -m synthetic verify [--out DIR]` recomputes digests and compares them with the golden file and with `dataset.json`, naming each mismatch.
- `python -m synthetic describe` prints versions and counts, never labels.
- `python -m synthetic golden --write` is maintainer-only.

There is no split, held-out, or seed option. Using another seed is a test-only API.

### D11. Held-out boundary

The catalogue contains no `H`/`HF`/`HB`/`HA` entries, and a test asserts their absence. 019 may reuse the generator library with its own sealed catalogue and seed outside the repository. It can prove disjointness against `evaluation/registry.json`; 017 does not implement that.

### D12. Tests

- **Reproducibility:** two generations are byte-identical and match the golden digests; changing the time zone or locale changes nothing; a different seed changes identifiers but leaves every label, count, and authored value unchanged; editing one recipe leaves other cases' generated values unchanged.
- **Manifest conformance:** the parsed manifest §4–§5 tables equal the catalogue: 69 cases, 52 families, 20 batches, 13/55 outcomes, and DC69 introduced by AS10. AS01–AS16 and AT01–AT38 IDs, with their targets, match §7.1 and §8.
- **Relationships:**
  - every reference realizes its declared intent, including DC08/DC09 sharing a PO line, DC02's 30 + 20 receipts, DC11/DC12 contention, and DC63's conflicting receipt supplier;
  - families share nothing undeclared;
  - DC69 shares only DF07's supplier.
- **Value rules:**
  - valid numerics match §5.1, scale, and §5.5 capacity;
  - authored invalid raw text is present verbatim (DC52, DC53, DC60, DC61, DC64, DC66, DC67, DC68);
  - clean amounts satisfy §11.
- **CSV layout:** column order, CRLF, quoting, and record numbering. Parsing each file independently, header as record 1, reproduces the label provenance targets.
- **Identities:** occurrence keys are unique; document keys are unique per occurrence; keys are 1–256 characters without NUL; ingestion digests match file bytes; ordered file lists are as in D5.
- **Leakage and isolation:**
  - `runtime/` and `render/` contain no plan-ID pattern, outcome or check vocabulary, or recipe names;
  - no service source imports `synthetic`;
  - no held-out entries exist;
  - output defaults to a Git-ignored path.
- **Synthetic-only:** names come from vocabularies, and domains end in `.example`.
- **Label completeness (fail-closed):** every CSV case has every inventory slot exactly once. A test that deletes one authored result, or names an unknown template or check, makes generation fail. PDF-only slots are explicitly `pending_render`.
- **Oracle arithmetic:** every authored compared value, demand, limit, and metric is re-derived arithmetically from cited cells and must match. The helpers compute no results.
- **Seed invariants:** D13's relationships hold under the development seed and two other seeds.
- **Build isolation:** the Dockerfiles, Docker ignore files, and Compose build contexts and volumes are parsed; `synthetic/` and `output/` cannot enter any image or mount.

### Manifest entries delivered by 017 and left downstream

| Manifest entry | 017 delivers | Downstream |
| --- | --- | --- |
| DC01–DC15, DC17–DC37, DC40–DC69 (66 cases) | Structured records, CSV-path runtime inputs, labels | Execution and evaluation (048, 039, 042, harness) |
| DC16, DC38, DC39 (PDF with controlled extractor) | Structured records, reference CSVs, labels; render sources | PDF rendering and controlled-extractor outputs (018) |
| PDF real-provider runs (15 cases in DB1–DB3) | Render sources (P1/P2 layout and values) | PDFs, byte-identical DC09 PDF, PDF provenance targets (018) |
| DB1–DB20 | Reference data, CSV-path ingestion plans, batch tokens | PDF-path ingestion plans (018) |
| DC04 supplier notice, AS04 internal procurement email, DC69 supporting document | Authored contents and dates in `render/` | EML and document rendering (018) |
| FC01 (TXT email-like file) | Structured message source in `render/` | TXT rendering and intake classification (018) |
| AS01–AS16 | Step inputs (rejection target, corrected values, confirmed supplier, DC69 occurrence) and transcribed expected states | Replay execution (harness; owner unassigned) |
| AT01–AT38 | Transcribed assertions linked to cases and steps | Assertion execution (048, 039–041 tests) |
| Held-out H01–H18, HA1-1 to HA3-1, HF, HB | Nothing | 019 |
| Compared values, discrepancy metrics, citation targets | Authored for the CSV path (D8, D16) | PDF and EML targets (018); rule execution compares against them (048) |

### D13. Seed constraints for semantic presentation values

Names, addresses, and dates can affect supplier confirmation, pricing context, and evidence applicability, so the catalogue declares constraints and generation enforces them:

- **Supplier names.** Two-word bases are assigned from a seeded permutation of the vocabulary, so no two families share a base name. The DB3 pair is derived from one base: `<base> Supply Co` and `<base> Supplies Co`. DC15's invoice name is `<base> Supply`, near-identical to both.
- **Addresses.** Path-derived and checked unique. Each invoice's remit-to equals its supplier master address, and DC15's equals only the second candidate's.
- **Dates.** Drawn inside declared windows. PO dates precede invoice dates. For PE-D1 the notice date precedes the authored effective date (2026-10-01), which is on or before DC03's and DC04's invoice dates. Receipt dates stay metadata (contract L4).
- **Identifiers.** Unique by kind except declared duplicates (DC08 = DC09; DC43 = DC44). DC16's PO number must contain `0`, so 018's `0`→`O` misread is possible. DC69's AS12 corrected number differs from every other number.

Invariant tests run under the development seed and two alternative seeds.

### D14. Build, mount, and payload isolation

Repository evidence, checked by tests rather than assumed:

- **Root build context.** The backend image builds from the repository root, using `backend/Dockerfile.dockerignore`. That file denies everything (`**`) and allowlists named paths; `synthetic/` and `output/` are not among them.
- **COPY instructions.** No backend COPY names them.
- **Other images.** The workflow and frontend images build from their own directories.
- **Compose mounts.** Named volumes, plus the private configuration bind mount at `/private`.

Tests parse these files and fail if `synthetic/` or `output/` could enter a build context or mount.

Payloads stay clean too:

- `runtime/` and `render/` carry no plan, label, seed, or catalogue metadata. `dataset.json` keeps the seed identifier at the dataset root, outside both.
- `render/` holds document content and necessary layout metadata. A handoff requirement tells 018 never to forward render files to runtime or models.

This is build and payload isolation only. Database roles, deployment, and storage enforcement remain 019.

### D15. Replays are transcribed, not executed

`evaluation/action-steps.json` transcribes manifest §7.1 rows, the §7.3 replays (Q1–Q6), and the affected-case table verbatim, and adds the concrete inputs the steps need. Nothing executes them.

No backlog story owns replay execution and scoring. A proposed follow-up, an evaluation harness for replays, staged labels, and scoring against the §19.3 keys, is recorded in the task record for later assignment. 048 and 042 are not expanded.

### D16. Label conventions to review

Interpretations used where the contract leaves a representation open. Items 1–8 are authored explicitly and listed in `dataset.json`; item 9 is a review clarification for the 018 handoff and does not change generated output.

1. **`required_fields`.** At invoice scope it covers the §10.3 known-field list (`invoice_number`, date, currency, tax, shipping, discount, total). At line scope it covers `line_number`, `item_code`, `quantity`, `unit`, `unit_price`, `line_amount`. Confirmed links are judged by the link checks.
2. **Unable reasons.** An `unable_to_evaluate` result uses the contract's reason code where §10.2 names one (`missing_required_field`, `supplier_unresolved`, `missing_po`), otherwise `null`. It also carries an authored `because` list naming the unavailable prerequisites. No codes are invented.
3. **Coverage participation.** Each participating line has a demand class (confirmed, potential, repeated mapping, unbounded) and an authored case-level result. Confirmed lines take the PO-line result. Others are `unable_to_evaluate`, following §12.7 ("its own coverage is `unable_to_evaluate`") and §12.6.
4. **Unmatched PO reference.** An unmatched PO reference (DC18, DC20, DC22) makes `po_link` `unable_to_evaluate` (`missing_po`), not `fail`, because the referenced PO is absent from the frozen snapshot.
5. **Repeated mapping and line numbers.**
   - Repeated-mapping lines (DC27, DC29, DC31) record `unsupported_repeated_po_line_mapping` as an unsupported issue. Their `po_line_link` and `unit_price_vs_po` are `unable_to_evaluate`, and `unit_compatibility` and arithmetic pass.
   - DC61's repeated line number makes `record_structure` fail. That line key's line checks, the invoice total, and the coverage on its PO line are `unable_to_evaluate`.
6. **Reference issues.** Reference-data issues (DC35 key conflict, DC63 relationship conflict) are labeled at batch scope, not as case input issues. Each finding names the receipt line, the conflicting columns with cited cells (both conflicting rows for DC35; the receipt and PO-line supplier cells for DC63), the affected PO lines and cases, and the blocked PO-line checks (`receipt_coverage` for both). Generation fails unless the cited rows really differ on exactly those columns, the affected PO lines and cases equal the referenced PO lines and their participants, every blocked check is `unable_to_evaluate` on the PO line and for each participating case, and no conflicting row is a contributing receipt.
7. **Metrics.**
   - Invoice value, `quantity × unit price`, accompanies any emitted price or quantity metric.
   - Price variance, `(invoice price − PO price) × quantity`, where a price comparison fails.
   - Unsupported quantity value, `(confirmed demand − limit) × invoice unit price`, only when a failing PO line has exactly one participant and it is confirmed.
   - PO-line shortfall, confirmed demand − limit, only when all participating demand is confirmed.
   - A ceiling excess is not a contract-defined metric and is not emitted.
8. **Citation targets.**
   - Price observations cite the invoice line price and PO line price cells.
   - Coverage observations cite participant quantity cells and authored contributing receipt cells.
   - Arithmetic observations cite stated amounts.
   - Email context is `pending_render`.
   - Targets are attached to completed `pass` and `fail` observations of those types only.
9. **Pending provenance of omitted fields (review, November 3, 2026).** On PDF-only cases, an intentionally absent field (for example DC38's `po_number`) has expected value `unknown` with provisional `pending_render` provenance. Once 018 renders the document, its provenance is `absent`, as on the CSV path (DC65). Rendering does not reopen settled business rules, check results, issues, or outcomes.

### Contract §16 label schema: delivered and downstream

| §16 group | 017 (CSV path) | Downstream |
| --- | --- | --- |
| Identity | Complete | — |
| Expected fields and provenance | Values and classifications; CSV cell targets | PDF page and box targets, EML offsets (018) |
| Expected links and candidate sets | Complete, authored | — |
| Expected checks | Complete inventory with compared values and citation targets | PDF-only cases' checks (018 controlled outputs) |
| Expected issues | Complete, authored | — |
| Expected outcomes by stage | Initial stage; later stages transcribed per action step | Execution of stages (harness follow-up) |
| Action steps | Inputs and transcribed expectations | Execution |

## Risks / Trade-offs

- **Authoring effort and error.** 69 hand-authored entries can disagree with the manifest. Mitigation: conformance tests parse the manifest tables, and authoring is reviewed per batch.
- **Authoring errors in explicit results.** A wrong authored result is still possible. Mitigation: per-batch review against the contract and manifest; assertion links (for example AT23 for DC62) checked against labels; arithmetic verification of every authored number. Rule execution (048) may later surface disagreements; those are investigated against the contract, never fixed by copying engine output into labels.
- **Committed development seed and labels.** These are public by design, and runtime isolation is enforced by layout and by 019, not secrecy. Held-out material is never generated here.
- **Golden churn.** Any byte change needs a reviewed golden update; that is intended.
- **CRLF records.** RFC 4180 endings make text diffs noisier. Digests, not diffs, are the reproducibility evidence.

## Open Questions

None blocking implementation. Resolved on November 2, 2026 by the user:

- Root `synthetic/` package on Python 3.13, standard library only, no service imports.
- Stable path-based seeding.
- Generated datasets Git-ignored; catalogue, seed, generator, and golden digests committed.
- PDF, EML, and TXT rendering, FC01, and controlled-extractor outputs stay with 018, with explicit handoffs.
- Development only.

The user's revisions are applied: fail-closed labels (D7), the independent oracle (D8), seed constraints (D13), isolation (D14), and replay transcription (D15).

For story-owner review during implementation review, not blocking: the label conventions in D16, and the replay-harness follow-up's owner (D15).
