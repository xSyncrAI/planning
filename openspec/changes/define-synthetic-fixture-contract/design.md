# Design

## Context

See proposal.md for motivation. The repository has three independent scaffolds and no persistence, intake adapters, generator, or reconciliation rules. Relevant constraints come from the [architecture](../../../docs/architecture/SyncrAI-MVP1-Architecture.md) (decimal strings/`NUMERIC`, frozen batch snapshot and invoice registry, separate processing/outcome/freshness dimensions in §7, labels outside workflow access), the [feature table](../../../docs/product/SyncrAI-MVP1-Features.md) (predefined formats, a few known PDF layouts), the [roadmap](../../../docs/product/SyncrAI_Product_Context_and_Roadmap.md) (one currency, one PO per invoice, multi-PO allocation deferred), the [intake design](../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md) (PDF, CSV, TXT, EML), and the [scenario draft](../../../docs/product/xSyncrAI-MVP1-Business-Scenarios.md).

xSyncrAI-016 depends on xSyncrAI-005 (DDL) and xSyncrAI-008 (HTTP contracts), both To Do and owned elsewhere. This design therefore fixes logical semantics and states physical/interface assumptions as alignment dependencies rather than guesses.

## Goals / Non-Goals

**Goals:**

- One versioned fixture contract (v0.1) that 017, 018, 019, 024, 043, and 048 can consume without inventing policy.
- Conservative semantics: uncertainty blocks clearance; proven failures stay visible; nothing is silently merged, rounded, defaulted, or discarded.
- An auditable inventory and evaluation plan whose counts and coverage claims are honest.

**Non-Goals:**

- Generators, PDFs, adapters, migrations, APIs, or harness code.
- Product-wide policy for tolerances, amendments, review authority, TXT email, or receipt allocation beyond fixture v0.1.
- Authoring held-out values, inputs, or answer labels in this repository.

## Decisions

### D1. Deliverables are a contract document plus a manifest

Apply writes `docs/product/xSyncrAI-Fixture-Contract-v0.1.md` (normative tables) and `docs/product/xSyncrAI-Fixture-Manifest-v0.1.md` (development cases in full; held-out by scenario type, family, batch, path, layout, and expected initial outcome only). The scenario draft keeps its role as an example companion and links to the contract for conventions it previously proposed. Alternative: extend the draft in place — rejected because its "illustrative" status and the authoritative contract would blur.

### D2. Invoice structure

Multi-line invoices; at most one PO per invoice; each confirmed line maps to one line of that PO. Repeated mappings to one PO line are unsupported structure routed to review. Alternative single-line only — rejected because line-level labels and price/quantity combinations could not be tested.

### D3. Zero tolerance with per-line ROUND_HALF_UP

Scale 3/4/2 (quantity/unit price/money); exact decimal arithmetic; per-line rounding; totals from stated line amounts; no input rounding. Alternatives: ROUND_HALF_EVEN (less intuitive for AP reviewers), rounding unit price first (accumulating error), full-precision comparison (false failures).

### D4. Coverage is a comparison, never an allocation

Aggregate demand per PO line against eligible receipts and ordered quantity, with confirmed and potential (upper-bound) demand and the four-step evaluation order in the expectations spec. Alternatives: FIFO by invoice date (system makes an unauthorized business choice; can auto-clear the wrong invoice), flag only "overflowing" invoices (still needs an order), ignore unconfirmed demand (auto-clears on an incomplete snapshot).

### D5. Candidate completeness from declared closed-world assumptions

Completeness rests on declared fixture assumptions (all relevant PO lines present, canonical item codes, verified exclusion fields only), not on matcher output. Item codes from structured CSV are fixture-canonical; item codes extracted from PDFs are unverified until confirmed. Expected candidate sets exist only in labels.

### D6. Identity

Source invoice record ID groups invoice rows and is distinct from UUIDs, document identity, and content hash. Reference keys are logical identities; whether they become physical constraints is a 005 decision. Each ingestion is an occurrence with an idempotency identifier so retries differ from new ingestions.

### D7. Duplicate rule and disposition

Candidate = confirmed supplier + exact invoice number. Detection is preserved; human disposition is recorded as resolution with provenance; decisions are per case. A rejection refreshes affected snapshots but does not resolve the retained case. Alternative requiring supplier, number, amount, and PO — rejected because it misses altered resubmissions.

### D8. State dimensions follow architecture §7

Processing `not_started | queued | running | completed | failed`; business outcome `pending | awaiting_review | auto_cleared | human_resolved | rejected`; freshness current/stale. Check-level execution state (`not_run | pending | processing_failed | completed`) is separate from check results. Exact API enums are finalized with 008, not here. Rejection is permitted from `pending`, so `pending` (not null) remains the initial outcome.

| Situation | Processing | Freshness | Business outcome shown |
| --- | --- | --- | --- |
| New case, not analyzed | `not_started`/`queued` | — | `pending` |
| First run failed | `failed` | — | `pending` (failure visible) |
| Accepted current run | `completed` | current | derived outcome |
| Input changed after outcome | `queued`/`running` | stale | prior outcome as history only; not closable |
| Rerun failed after change | `failed` | stale | prior outcome as history only |
| Unchanged rerun (including failed) | any; failure visible | current (not made stale) | accepted outcome and closure eligibility remain |
| Authorized rejection at any point | unchanged | unchanged | `rejected`; late results cannot reopen it |

### D9. Layouts

One invoice CSV (row per line, repeated header, source record ID, raw supplier name and optional remit-to address); supplier, PO (row per line), and receipt (row per receipt line) CSVs; two text-based single-page PDF layouts; one `text/plain` EML format. Canonical CSV lexical form forbids leading zeros as a format choice; PDF/EML source text may contain formatting and is normalized without inventing values.

### D10. Split, inventory, and isolation

Families are connected components over shared evidence/context, duplicates, pricing events, action sequences, variant pairs, and near-identical supplier sets, computed before split assignment. Each batch belongs to one split; labels are per declared batch composition.

Held-out planning target (structure only; values are generated and frozen outside this change):

| Families | Scenario types | Cases | Batch | Expected initial |
| --- | --- | --- | --- | --- |
| 5 | Clean single-line ×3, clean partial receipts, clean two-line | 5 | HB1 | `auto_cleared` |
| 1 | Price mismatch + supplier notice (one pricing event) | 2 | HB1 | `awaiting_review` |
| 1 each | Quantity shortfall; missing quantity; line arithmetic; price + quantity | 4 | HB1 | `awaiting_review` |
| 1 | Duplicate pair | 2 | HB1 | `awaiting_review` |
| 1 | Contending invoices on one PO line | 2 | HB1 | `awaiting_review` |
| 1 | Two-line with one quantity exception | 1 | HB1 | `awaiting_review` |
| 1 | Missing PO | 1 | HB2 | `awaiting_review` |
| 1 | Ambiguous supplier | 1 | HB3 | `awaiting_review` |

Totals: 18 cases, 15 families, 3 batches; CSV and PDF variants per case; P1/P2 balanced 9/9. Action steps: A1 supplier confirmation then rerun (2 steps), A2 reject duplicate, rerun retained case, resolve retained case (3), A3 resolve price only (1). Isolating missing-PO and ambiguous-supplier cases keeps the 5/13 split independent of batch-wide uncertainty.

Development planning counts (provisional until the exact manifest):

| Category | Content | Count |
| --- | --- | --- |
| Business invoice cases | One of each scenario type incl. pricing pair, duplicate pair, contending pair, two-line, missing PO, ambiguous supplier | 15 |
| Recovery/control invoice case | Injected PO misread (PDF path, controlled extractor) | 1 |
| Coverage/demand contract cases | Candidate upper bound (fits, exceeds, proven fail), no-candidate and unknown-quantity scopes, repeated mapping ×3, cumulative ceiling, receipt key conflict, trustworthy vs untrustworthy empty set, duplicate-uncertainty scopes | 27 |
| Rounding/precision/boundary cases | F1–F5 variants, zero line amount, price 0.0001, demand at/above receipt and ordered limits | 13 |
| Structural/required-field cases | Header conflict (non-identity field), repeated line number, unit mismatch, receipt relationship conflict, missing tax, missing invoice date | 6 |
| File-level controls | Unsupported TXT | 1 file |
| Action steps | Duplicate sequence (3), resolve one issue (1), injected correction + rerun (2), unchanged rerun (1) | 7 steps |

These were planning targets. The enumerated [manifest](../../../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md) §3 reconciles them to 69 invoice cases (68 in initial batch compositions plus one introduced by an action step), 1 file control, and 14 action steps, and explains each difference.

Contract cases are CSV-only unless the rule concerns PDF/EML handling. Each DB15/DB16-style fixture uses its own confirmed supplier and PO so unknown or malformed values block only their own PO lines.

Metric keys, reporting sections, and isolation follow the evaluation spec. Shared PO-line results are keyed by evaluation execution, path, snapshot, PO-line key, and check type.

### D11. Fixture-only assumptions recorded as such

B04 and amendment authority are deferred from fixture v0.1 (not from MVP). B03 is mandatory. A3 uses a declared synthetic reviewer role for price resolution, pending alignment with the reviewer-decision implementation (040). A1 treats the supplier master as trusted synthetic reference and remit-to address as sufficient corroboration under a declared review procedure.

### D12. Reviewer clarifications (October 28, 2026)

- An established unsupported condition fails its compatibility check, with an unsupported issue category; dependent checks are unable to evaluate. This keeps proven incompatibility distinct from unevaluable dependents and out of business-exception metrics.
- Uncertain duplicate detection prevents closure by an existing resolution.
- Input and unsupported issues are never closed by `human_resolved`; only correction or rejection clears them.
- Provenance support requires cited source text; bounding boxes are optional and localization is reported separately.
- The current-outcome representation while analysis is stale stays pending with story 008 (M7).

## Alignment dependencies (contract level, not implementation)

016 needs these interfaces documented and agreed; it does not wait for the stories to be implemented.

| ID | Interface to agree | Owner story |
| --- | --- | --- |
| M1 | Total precision/range for quantity, price, money | 005 |
| M2 | ID formats/lengths; source ID vs UUID; physical uniqueness for logical keys | 005, 008 |
| M3 | Immutable snapshot contents: receipts, invoice registry with rejection state, candidate links | 005 |
| M4 | `item_code` retained on PO lines and invoice lines | 005 |
| M5 | Storage/access boundary for labels, manifests, seeds | 006, 019 |
| M6 | Issue identity stable across reruns | 005 |
| M7 | Result, execution-state, processing, freshness, outcome, issue-category enums; decimal strings | 008 |
| M8 | Provenance storage for source location, raw and normalized text; bounding boxes optional | 005 |
| M9 | Idempotent intake occurrences | 005, 022, 027 |
| R1 | Reviewer authority and scoped resolution/rejection semantics | 040 |
| O1 | Whether TXT is a supported email layout | 024 |
| O3 | CSV and EML adapter contracts | 024 |
| SV | Stale-result rejection, decision concurrency/idempotency, persistence/recovery, label-access isolation verified by service tests | 006, 019, 038–041 |

## Risks / Trade-offs

- [016 drafted before 005/008] → logical contract only; alignment tasks gate Done; mismatches revise this change, not silently the DDL.
- [Conservative blocking lowers auto-clear rates] → intended for a safety-first demo; reported with denominators.
- [Closed-world candidate assumption may not hold for real uploads] → declared as fixture limitation, not product behavior.
- [No cross-batch invoice history] → declared limitation; no global availability claims.
- [Small held-out cohort] → counts with denominators, dependent-family disclosure, no generalization claims.
- [Held-out leakage via seeds/manifests] → freeze before evaluation, log compromise, retire cohort.
- [EML-only may conflict with "saved email text" in feature 1 and 024] → O1 stays open.

## Contradictions and tensions found

- Feature 1 and story 024 mention "saved email text"; intake allows TXT. EML-only is a narrowing, kept open as O1.
- The scenario draft's B11 lists supplier, number, amount, and PO; the approved candidate rule needs only confirmed supplier and invoice number. B11 remains a valid example.
- The scenario draft's B08 assumes an OCR-style misread, which text-based PDFs do not naturally produce; B08 becomes an injected recovery test.
- The scenario draft's C13 blocked sign-off until tolerance/rounding existed; v0.1 resolves this for fixtures only.
- Roadmap open decisions on review authority and business rules remain open product-wide; v0.1 answers them only as fixture assumptions.
- The backlog lists 016 as depending on unfinished 005/008; this change proceeds at the logical level.
