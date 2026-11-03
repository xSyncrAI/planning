# Design

## Context

See proposal.md for motivation. The repository has three independent scaffolds and no persistence, intake adapters, generator, or reconciliation rules. Relevant constraints come from the [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md) (decimal strings/`NUMERIC`, frozen batch snapshot and invoice registry, separate processing/outcome/freshness dimensions in §7, labels outside workflow access), the [feature table](../../../../docs/product/SyncrAI-MVP1-Features.md) (predefined formats, a few known PDF layouts), the [roadmap](../../../../docs/product/SyncrAI_Product_Context_and_Roadmap.md) (one currency, one PO per invoice, multi-PO allocation deferred), the [intake design](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md) (PDF, CSV, TXT, EML), and the [scenario draft](../../../../docs/product/xSyncrAI-MVP1-Business-Scenarios.md).

xSyncrAI-016 depends on xSyncrAI-005 (DDL) and xSyncrAI-008 (HTTP contracts). This design was drafted while both were To Do, so it fixes logical semantics and states physical/interface assumptions as alignment dependencies rather than guesses. 005 (reviewed data model and reference SQL), 006 (migrations and service roles), and 008 (HTTP contract foundation) are now Done. D13 records the alignment against the delivered storage, and D15 records the story owner's acceptance of the delivered 008 interface.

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

Source invoice record ID groups invoice rows within one document (D14) and is distinct from UUIDs, document identity, and content hash. Reference keys are logical identities; whether they become physical constraints is a 005 decision. Each ingestion is an occurrence with an idempotency identifier so retries differ from new ingestions.

### D7. Duplicate rule and disposition

Candidate = confirmed supplier + exact invoice number. Detection is preserved; human disposition is recorded as resolution with provenance; decisions are per case. A rejection refreshes affected snapshots but does not resolve the retained case. Alternative requiring supplier, number, amount, and PO — rejected because it misses altered resubmissions.

### D8. State dimensions follow architecture §7

Processing `not_started | queued | running | completed | failed`; business outcome `pending | awaiting_review | auto_cleared | human_resolved | rejected`; freshness current/stale. Check-level execution state (`not_run | pending | processing_failed | completed`) is separate from check results. Exact API enums are finalized with 008, not here. Rejection is permitted from `pending`, so `pending` (not null) remains the initial outcome.

| Situation | Processing | Freshness | Business outcome shown |
| --- | --- | --- | --- |
| New case, not analyzed | `not_started`/`queued` | — | `pending` |
| First run failed | `failed` | — | `pending` (failure visible) |
| Accepted current run | `completed` | current | derived outcome |
| Input or batch context changed after outcome (D14) | any, until an accepted rerun | stale | no current outcome; prior outcome as history only; not closable |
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

These were planning targets. The enumerated [manifest](../../../../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md) §3 reconciles them to 69 invoice cases (68 in initial batch compositions plus one introduced by an action step), 1 file control, and 16 action steps, and explains each difference.

Contract cases are CSV-only unless the rule concerns PDF/EML handling. Each DB15/DB16-style fixture uses its own confirmed supplier and PO so unknown or malformed values block only their own PO lines.

Metric keys, reporting sections, and isolation follow the evaluation spec. Shared PO-line results are keyed by evaluation execution, path, snapshot, PO-line key, and check type.

### D11. Fixture-only assumptions recorded as such

B04 and amendment authority are deferred from fixture v0.1 (not from MVP). B03 is mandatory. A3 uses a declared synthetic reviewer role for price resolution. The story owner approved it, and TXT as an unsupported layout, for fixture v0.1 only on October 29, 2026; product-wide authority stays with 040 and TXT support with 024. A1 treats the supplier master as trusted synthetic reference and remit-to address as sufficient corroboration under a declared review procedure.

### D12. Reviewer clarifications (October 28, 2026)

- An established unsupported condition fails its compatibility check, with an unsupported issue category; dependent checks are unable to evaluate. This keeps proven incompatibility distinct from unevaluable dependents and out of business-exception metrics.
- Uncertain duplicate detection prevents closure by an existing resolution.
- Input and unsupported issues are never closed by `human_resolved`; only correction or rejection clears them.
- Provenance support requires cited source text; bounding boxes are optional and localization is reported separately.
- The current-outcome representation while analysis is stale stays pending with story 008 (M7). Resolved by D15.

### D13. Alignment against delivered 005/006 storage (October 29, 2026)

- **Numeric capacity adopted.** Absolute quantity and unit price below 10^12, money below 10^16, with scales 3/4/2, matching domains `app.qty`, `app.price`, and `app.amount`. These are storage capacities, not business limits: the field-specific domains still decide support. Quantities and unit prices must be positive, so zero or negative values that fit are preserved and classified unsupported. Stated money may be zero, and negative money that fits is preserved and classified unsupported. Out-of-capacity and excess-precision raw text is preserved and never truncated, rounded, or coerced. Out-of-capacity values are input validation issues (fixture code `out_of_range`, approved in D14), ordered after malformed and excess precision and before unsupported. Alternative: treat them as unsupported — rejected because unsupported values are preserved as typed values, which these cannot be. Derived values are exact and not capped; arithmetic-context sizing belongs to 048, and HTTP decimal strings to 008.
- **Storage evidence recorded, not owner sign-off.** Contract §17.4 cites the tables, constraints, and recorded test evidence for M1–M9, R1, O1, and O3, and separates storage support, open interface decisions, and runtime enforcement. Unchanged-rerun behavior (D8) and the business rules above are unchanged.
- **Mismatches reported, not narrowed.** Source identifiers occupy three storage namespaces (business IDs in `app.source_id`, source-record IDs per document, occurrence idempotency keys per intake scope). Source-invoice grouping is per document, provenance is keyed by document rather than occurrence, typed integers are 32-bit, and shared-context changes invalidate the whole batch. These were reported for owner decision rather than silently changing the contract; D14 records the decisions.

### D14. Owner decisions on alignment (October 29, 2026)

Recorded by the story owner for fixture v0.1; not agreements by other story owners.

- **Grouping:** document identity plus `source_invoice_record_id`, never across documents. The same ID in different documents creates separate, possibly duplicate, records, matching `app.source_records` uniqueness. Alternative: batch-wide grouping, rejected because it would need a 005 schema change and could merge unrelated files.
- **Provenance identity:** references carry `occurrence_key` (renamed from `occurrence_id` in D15) and an opaque, harness-generated `document_key` (1–256 characters, fixture-only) unique within the occurrence. The file name is metadata only and a content hash is never identity, so same-named or byte-identical files stay distinct. Occurrences may contain several files. Application UUIDs, source identifiers, and fixture plan IDs stay separate, and the harness maps UUIDs. Alternative: one file per occurrence, rejected as an artificial intake restriction.
- **Capacities:** business identifiers, source invoice record IDs, and occurrence keys are 1–256 characters. Only business identifiers use the reviewed character set; the raw keys use the new `key` type. Typed `text` is at most 4,096 characters; raw evidence, email bodies, and citation text are not limited. Line numbers are 1–2,147,483,647. Numeric capacities are unchanged (D13). These are fixture and adapter limits, not raw-storage constraints.
- **Classification:** `out_of_range` approved. Every applicable finding is recorded, and the field class follows the fixed order. A malformed number records only the malformed finding, since nothing else can be evaluated. Nonpositive line numbers stay malformed under the positive-integer rule.
- **Freshness:** delivered conservative invalidation is adopted. A shared-context change makes every non-rejected case in the batch with an accepted analysis stale until its own accepted rerun. A stale case has no current outcome (null in labels), keeps its previous outcome as history, and cannot be closed; there is no `stale` outcome value. Action sequences are independent, identified replays with declared initial accepted states, labeled for every affected case at each stage. Replay setup and step reruns are executions additional to the 84 planned case/path runs. DC69's first accepted analysis and post-correction rerun are recorded as steps AS15–AS16 rather than assumed. Unchanged reruns are unchanged (D8). The null current outcome is a fixture representation; D15 accepts the matching HTTP representation.

### D15. Acceptance of the delivered 008 HTTP foundation (November 2, 2026)

The story owner, Hao Huynh, accepted the interface choices delivered in 008 business foundation release 1.0.1 for fixture v0.1, after a cross-check against its schemas, examples, semantic validators, guide, and maintained specification. This is the 016 owner's acceptance of a delivered interface, not a new agreement by another person or story owner. Mapping and evidence are in contract §17.6.

- **Accepted choices:** processing, freshness, current outcome, and last accepted outcome are separate; a stale non-rejected case has a null current outcome; unchanged reruns keep the accepted current analysis. Check execution state, result, and issue category are separate. Decimals are exact strings with value-preserving canonicalization. Application UUIDs are separate from source identifiers and harness keys. Intake retries use the authorized intake scope, an idempotency key, and payload equality; a changed payload returns 409 `idempotency_conflict`.
- **Keys exclude NUL.** The `key` type follows `OpaqueKey`, so a NUL-containing key is `malformed_value`. Alternative: keep "any UTF-8 text" and let the transport refuse such keys. Rejected, because the fixture would then define keys the interface and PostgreSQL `text` cannot carry.
- **Decimals compare by value.** Wire `"40"` matches source `40.0000`; the source text is preserved separately as cited raw text, and display strings are not compared with the wire form. Alternative: require label strings to equal wire strings. Rejected, because canonicalization is value-preserving and labels already record source text.
- **Identity mapping.** The fixture field `occurrence_id` is renamed `occurrence_key`, so it cannot be confused with the 008 UUID `occurrence_id`. The harness submits it as `idempotency_key` in the `owner-batch` scope. It maps source records through the document UUID and `source_record_key`. No plan ID or label is sent.
- **Interface versus runtime.** The identity tuple, payload equality, and conflict outcomes are agreed interface behavior. Fingerprint serialization, staging, persistence, concurrent retries, and authorization during retries are runtime work for 022, 023, and 027; none is verified here.
- **Release pinning.** 016 now cites 2.0.0. Its foundation differs from 1.0.1 only by `uniqueItems` on `document_ids`, descriptions, two validators, and three corrected CSV example records, so the accepted 1.0.1 choices carry over unchanged. A later component change requires rechecking contract §17.6. The inherited 1.1.0 and 1.2.0 application functionality is not approved by 016.
- **Gap B1, document identity mapping (follow-up, November 2; closed the same day).** No release up to 1.2.0 guaranteed how `IntakeOccurrence.document_ids` corresponds to submitted files, and `app.documents` stores no position. The harness must not assume order without a released guarantee. Closed by the story owner's acceptance of reviewed release 2.0.0 (commit `7ce65d1`): `document_ids` has one distinct UUID per admitted file in submitted order, with an identical list on replay (contract §17.6). Recommended resolution: a new 008 release stating ordered, replay-stable, one-per-file correspondence for the existing shape, with intake persisting each document's submitted position. Alternative: an explicit per-file mapping, which changes the wire shape. Released files are not edited. 016 stays In Progress until a released guarantee is accepted. Treating it as a non-blocking note was rejected, because without it runtime document references cannot be translated to document keys.
- **Citation clarifications, resolved by 2.0.0:**
  - CSV `record` counts the header as record 1, and the corrected examples cite record 2. 016's numbering is unchanged.
  - EML header offsets are code points into the stored raw header value, `[0, length)` for a whole value, and `text_raw` equals the slice.
  - Repeated headers are reported as ambiguous, never selected.
- **Remaining non-blocking notes:**
  - Code-point length for schema-only consumers.
  - Check type, scope, and derived provenance (043, 048).

## Alignment dependencies (contract level, not implementation)

016 needs these interfaces documented and agreed; it does not wait for the stories to be implemented. Status against delivered storage is in contract §17.4, owner decisions and what remains are in §17.5, and the accepted 008 interface (M1, M2, M7, M8, M9) is in §17.6.

| ID | Interface to agree | Owner story |
| --- | --- | --- |
| M1 | Total precision/range for quantity, price, money (adopted, D13) | 005 |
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

- [016 drafted before 005/008] → logical contract only; alignment tasks gate Done; mismatches revise this change, not silently the DDL. 005/006 storage has since been checked (D13), and the delivered 008 interface accepted (D15).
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
- The backlog lists 016 as depending on 005 and 008, both now Done; this change proceeds at the logical level, records storage alignment in D13, and records interface acceptance in D15.
