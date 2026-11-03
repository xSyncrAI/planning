# xSyncrAI-017 — Generate deterministic structured records

| Field | Value |
| --- | --- |
| Status | Done (development generator; independent review passed November 3, 2026 at commit `a847c8c`) |
| Phase / scope | Phase 1 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner / estimate | Unassigned / Unestimated |
| Dependencies | xSyncrAI-016 (Done) |
| OpenSpec change | [`generate-structured-fixture-records`](../openspec/changes/archive/2026-11-03-generate-structured-fixture-records/proposal.md) (archived November 3, 2026) |

## Objective

Generate the development fixtures of the reviewed [fixture contract v0.1](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md) and [manifest](../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md) reproducibly: linked suppliers, PO lines, receipts, and invoice records for the clean and controlled exception cases, using synthetic values only. [Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-017--generate-deterministic-structured-records) is maintained from JSON.

## Proposed plan

Details are in the [design](../openspec/changes/archive/2026-11-03-generate-structured-fixture-records/design.md) and the [requirements](../openspec/changes/archive/2026-11-03-generate-structured-fixture-records/specs/synthetic-fixture-generation/spec.md).

- **Generator and catalogue:** a stdlib-only root package `synthetic/` with a declarative development catalogue, one file per batch DB1–DB20. Business-significant values are authored from the manifest and contract examples. The seed drives only identifiers, keys, names, addresses, and dates through a hash-derived, order-independent value stream.
- **Output:** written to the Git-ignored `output/synthetic/v0.1/development/`.
  - `runtime/`: CSV inputs and ordered ingestion plans with opaque keys.
  - `render/`: sources for 018.
  - `evaluation/`: authored labels, plan map, identifier registry, action steps, and assertions.
- **Reproducibility:** byte-identical output for the same seed, generator version, and catalogue, pinned by committed golden digests.
- **CLI:** `generate`, `verify`, `describe`, and `golden --write`; no held-out option.
- **Delivers:** the 66 CSV-path cases' inputs and labels, structured sources for all 69 cases, ingestion plans for DB1–DB20, and AS/AT inputs and transcriptions.
- **Downstream:**
  - 018: PDFs, emails, FC01, and controlled-extractor outputs;
  - 019: held-out generation and sealing;
  - 048: rule execution, checked against 017's authored labels.

The full map is in the design.

## Approved decisions (November 2, 2026)

Approved by the user with revisions; details in the [design](../openspec/changes/archive/2026-11-03-generate-structured-fixture-records/design.md).

- **Package:** root `synthetic/`, Python 3.13 standard library only, with no service imports.
- **Seeding:** stable path-based generation.
- **Git:** generated datasets ignored; catalogue, development seed, generator, and golden digests committed.
- **018 handoff:** PDF, EML, and TXT rendering, FC01, and controlled-extractor outputs stay with 018. 017 supplies structured sources and explicit handoff requirements.
- **Scope:** development only, with no held-out values or seeds.
- **Revisions applied:**
  - fail-closed labels from an explicit check inventory (D7);
  - an independent authored oracle with compared values, citation targets, and defined metrics for the CSV path, with PDF and EML locations `pending_render` (D8);
  - seed constraints with invariant tests (D13);
  - evidence-based build and mount isolation, with deployment enforcement left to 019 (D14);
  - replays transcribed, not executed (D15).
- **Reviewed:** the label conventions in design D16, in the independent review of November 3, 2026.

## Proposed follow-up (not assigned)

**Evaluation harness for replays and scoring.** No backlog story owns:

- executing the AS01–AS16 sequences and replays Q1–Q6;
- applying staged labels to every affected case;
- scoring runs against the contract §19.3 metric keys.

017 supplies only the inputs and transcribed expectations. 048 (rules) and 042 (evaluation APIs) are not expanded to cover it. A backlog story should be created and assigned when the team decides; it is not added here.

## Implementation (November 2, 2026)

- **Generator:** [`synthetic/`](../synthetic/README.md), Python 3.13 standard library only. It holds the catalogue (DB01–DB20, templates, step inputs, verbatim manifest transcriptions), the development seed, vocabularies, the generator, the CLI, golden digests, and 113 tests.
- **Output:** 200 files in the Git-ignored `output/synthetic/v0.1/development/`. It covers 69 cases, 52 families, 20 batches, 66 CSV-path cases, 13/55 initial outcomes, 21 occurrences, and 57 labeled shared PO lines.
- **Labels:** fail-closed with authored compared values, citation targets, PO-line figures, and metrics. PDF and EML locations, and the checks of DC16, DC38, and DC39, are `pending_render` for 018.
- **018 handoff:** `handoff-018.json` and `render/` sources for 18 PDF documents, the DC04 notice, the AS04 email, the DC69 supporting document, and FC01.
- **Isolation:** tested against the actual Dockerfiles, Docker ignore files, and Compose builds and mounts, plus a payload leakage scan. Deployment enforcement remains 019.
- **Not done:** no services, migrations, held-out data, or replay execution.

## Review preparation (November 3, 2026)

Checked before committing for independent review; no scope was added.

- **DC35/DC63 batch findings:** each now names the receipt line, the conflicting columns with cited cells, the affected PO lines (`P35/1`, `P63/1`) and cases (DC35, DC63), and the blocked check (`receipt_coverage`). Generation fails if the cited rows do not differ on exactly those columns, if the affected scope differs from the referenced PO lines and their participants, if a blocked check is completed for the PO line or a participating case, or if a conflicting row contributes. 16 mutation tests cover this.
- **Repeated mapping vs repeated line numbers:** a test pins the distinct treatments. DC27, DC29, and DC31 have an unsupported issue, `repeated_mapping` demand, and passing structure and arithmetic. DC61 fails `record_structure` with one line key and `unbounded` demand on two PO lines.
- **Multiple seeds:** under three seeds, every expected link, candidate, PO-line key, citation, and provenance target resolves to that seed's rows in the same batch. Outcomes and check semantics, including batch labels, are compared across seeds separately, and the identifiers are shown to differ.
- **`pending_render`:** a test requires every pending entry to be a handoff owned by xSyncrAI-018 that carries no result, value, cell, or compared figure. PDF-only cases have pending links, issues, checks, and field provenance, with no metrics and no plan-map entry.
- **Golden digests:** rewritten with `golden --write` after all other checks passed. Only `dataset.json` (catalogue digest) and the DB14 and DB20 batch labels changed.

## Verification

Recorded November 2, 2026, and rechecked November 3, 2026, for the implementation (branch `plan/xsyncrai-017-structured-records`):

| Check | Result |
| --- | --- |
| `backend/.venv/bin/python -m pytest synthetic/tests` | 113 passed (November 3, 2026; 88 on November 2) |
| `ruff check` / `ruff format --check` on `synthetic/` | Clean |
| `python -m synthetic generate` then `verify` | 200 files written; verified against golden digests; a second `generate` refused the non-empty target (exit 2) |
| Golden digests | Written once with `golden --write`, after every non-golden check passed; no failing check was hidden |
| Reproducibility | Repeated runs byte-identical. A different time zone, locale, and hash seed changed nothing. Two alternative seeds changed identifiers only, with every semantic label equal. Editing DC03 changed only DC03's label and dependent files |
| Label completeness | Inventory present for every CSV case and PO line. 15 fail-closed mutation tests: omitted, unknown, out-of-inventory, resultless, `because`-less, invented-code, missing PO-line or participant result, missing authored expectation or candidates, disagreeing rows, malformed literal, held-out ID, float, unknown field |
| Oracle arithmetic | Line and total expectations, price compared values against cited cells, demand, limit, and shortfall figures for 57 PO lines, and case metrics. Contract values reproduced: B02 4200/200, B05 600, B12 6300/300/1050 |
| Relationships and raw values | Declared shared PO lines only; no undeclared shared identifiers across families; DC02 30 + 20 receipts; one receipt-supplier conflict (DC63); 12 verbatim raw inputs, including the quoted `"1,000"`; DC60 and DC61 structural conflicts; field classes match an independent §5 classifier |
| Seed invariants (3 seeds) | DB3 near-identical pair with remit-to matching exactly one master; no other shared base names; master evidence on confirmed invoices; notice < 2026-10-01 ≤ PE-D1 invoice dates; PO dates before invoice dates; declared duplicates only; DC16 `0`→`O` misread possible |
| Isolation | Payload scan (plan IDs, held-out IDs, label vocabulary, scenario names, seed); no service imports; output Git-ignored; root-context deny-all allowlist excludes `synthetic/` and `output/`; no COPY or mount names them |
| Manifest conformance | Cases, batches, transcriptions (16 steps, 6 replays, 9 affected rows, 38 assertions), and case assertion links match the manifest tables |

On November 3, 2026, `openspec validate generate-structured-fixture-records --strict` was valid, `scripts/render_backlog.py --check` matched, `git diff --check` was clean, and a fresh `generate` + `verify` matched all 200 golden digests.

Nothing beyond the generator is implemented. Python 3.13 runs and full-repository isolation checks above are the implementer's recorded evidence.

## Review and archive

- **Independent review (November 3, 2026):** passed at commit [`a847c8c`](https://github.com/xSyncrAI/planning/commit/a847c8cf88dc9d256924e08253d0445e5fda8bc2). The reviewer's own evidence:
  - independent generation wrote 200 files, and golden verification passed;
  - 113 tests passed under Python 3.12.14 in a reconstructed review workspace;
  - 246 additional compared-value and result checks found zero mismatches.

  The reviewer did not repeat the Python 3.13 runs or the full-repository isolation checks. Those remain the implementer's recorded evidence in the verification table above.
- **018 handoff clarification (review):** `pending_render` provenance on an intentionally absent field, such as DC38's omitted `po_number`, is provisional. Once 018 renders the document, that field's expected value is `unknown` and its provenance `absent`, as on the CSV path (DC65). Rendering does not reopen settled business rules, check results, issues, or outcomes. This is recorded in the [maintained spec](../openspec/specs/synthetic-fixture-generation/spec.md), design D16 item 9, and the [generator README](../synthetic/README.md). It does not change generated output or golden digests.
- **Scope of Done:** the development generator, catalogue DB01–DB20, development seed, golden digests, and tests, meeting the backlog acceptance for 017. No services, migrations, held-out material, rendering, or replay execution are implemented. Those remain with 018 (rendering, FC01, controlled-extractor outputs), 019 (held-out generation, sealing, deployment isolation), 048 (rules), and the proposed, unassigned replay-evaluation harness.
- **Archive:** [`2026-11-03-generate-structured-fixture-records`](../openspec/changes/archive/2026-11-03-generate-structured-fixture-records/proposal.md), with 17/17 tasks. Its delta spec was synced as the new maintained [synthetic-fixture-generation](../openspec/specs/synthetic-fixture-generation/spec.md) specification (24 requirements). Archived artifact links were deepened by one level to resolve from the archive. No merge into `main` or branch deletion occurred.
