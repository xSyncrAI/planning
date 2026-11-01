# xSyncrAI-016 — Define the synthetic scenario and label contract

| Field | Value |
| --- | --- |
| Status | In Progress (owner alignment decisions applied; 008 alignment and owner review pending) |
| Phase / scope | Phase 1 / MVP 1 core |
| Type / priority | Spike / P0 |
| Owner / estimate | Hao Huynh / Unestimated |
| Dependencies | xSyncrAI-005 (Done), xSyncrAI-008 (In Review); contract-level alignment required, not implementation. 006 (Done) supplies the migrated storage checked here. |
| OpenSpec change | [`define-synthetic-fixture-contract`](../openspec/changes/define-synthetic-fixture-contract/proposal.md) (active) |

## Objective

Produce fixture contract v0.1 and its manifest so stories 017, 018, 019, 024, 043, and 048 can proceed without inventing policy. [Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-016--define-the-synthetic-scenario-and-label-contract) is maintained from JSON.

## Confirmed decisions

Confirmed with the story owner during exploration on October 28, 2026. Details and alternatives are in the [design](../openspec/changes/define-synthetic-fixture-contract/design.md); requirements are in the change's [specs](../openspec/changes/define-synthetic-fixture-contract/specs/).

- Multi-line invoices, at most one PO, one PO line per confirmed invoice line; repeated PO-line mappings are unsupported structure routed to review.
- Zero tolerance; scale 3/4/2; per-line `ROUND_HALF_UP`; no input rounding; strict canonical CSV numerics.
- Shared-receipt coverage and cumulative PO ceiling are comparisons, not allocations; confirmed/potential demand with scoped uncertainty; no FIFO.
- Duplicate candidates: confirmed supplier + exact invoice number; per-case decisions; detection preserved separately from disposition; authorized rejection allowed while analysis is pending, failed, or stale.
- Layouts: invoice/supplier/PO/receipt CSV, two text-based PDF layouts, one `text/plain` EML format.
- Family-based splits; 18-case held-out acceptance cohort (structure only in this repository); separate injected recovery suite; runtime isolation and evaluation independence.
- Fixture-only assumptions: B03 mandatory; B04 and amendment authority deferred from v0.1; A1 supplier-confirmation procedure; A3 synthetic reviewer authority.
- October 29, 2026 (story owner): the 005/006 numeric capacities are adopted for v0.1. Absolute quantity and unit price are below 10^12 and money below 10^16, with scales 3/4/2. These are storage capacities, not permission for unsupported values. Out-of-capacity and excess-precision raw input is preserved and never truncated, rounded, or coerced. Business rules and unchanged-rerun behavior are unchanged ([contract §5.5](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#55-supported-capacities), design D13).
- October 29, 2026 (story owner), fixture v0.1 only; details in design D14 and [contract §17.5](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#175-owner-decisions-and-remaining-alignment):
  - **Grouping:** invoice rows are grouped by document plus `source_invoice_record_id`.
  - **Provenance identity:** references carry occurrence and document key.
  - **Capacities:** identifiers, source record IDs, and occurrence keys are 1–256 characters (character set for business identifiers only); typed text is 4,096 characters; line numbers are 1–2,147,483,647. These are fixture and adapter limits, not raw-storage constraints.
  - **Classification:** `out_of_range` is approved, and overlapping findings are all recorded.
  - **Freshness:** batch-wide stale semantics apply (no current outcome, history kept, closure blocked), with per-stage labels for every affected case.
  - **Assumptions:** the synthetic authorized reviewer and TXT as an unsupported layout apply to fixture v0.1 only.
- October 29, 2026 corrections (story owner):
  - `document_key` is an opaque, harness-generated key of 1–256 characters (fixture-only capacity approved), unique within its occurrence; the file name is metadata only, and a content hash is never identity.
  - Independent replays are approved and identified with their initial accepted states (manifest §7.3). Their setup and reruns are executions beyond the 84 planned case/path runs.
  - DC69 is approved as otherwise clean. Its first accepted analysis and post-correction rerun are recorded as AS15–AS16 (manifest §7.4).
  - A planned capacity-boundary verification table is in contract §5.6; it is not executed, and executable coverage remains downstream.

## Deliverables (draft)

- [Fixture contract v0.1](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md): schemas, value rules, identities, layouts, provenance, checks, rounding, receipt coverage, duplicates, decisions and outcomes, exception combinations, label schema, split boundaries, and an acceptance coverage matrix (§2).
- [Fixture manifest v0.1](../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md): 69 development invoice cases (68 initial plus one introduced by an action step), 1 file control, 16 action steps, and 38 assertions in 52 families and 20 batches (84 path runs); held-out plan of 18 cases, 15 families, 3 batches (5/13), and 6 action steps, structure only.
- The [business-scenario draft](../docs/product/xSyncrAI-MVP1-Business-Scenarios.md) links to the contract for the conventions it supersedes.

Enumerated counts differ from the design's planning targets (62 cases, 7 steps). Manifest §3 explains each difference. Counts stay provisional until review and alignment.

## Reviewer decisions (October 28, 2026)

Decided by the story owner and recorded in the contract (§9, §10.1, §13, §14.3, §14.5) and specs:

- (a) An established incompatibility fails its compatibility check with an unsupported issue; dependent checks are `unable_to_evaluate`.
- (b) Uncertain duplicate detection prevents closure by an existing resolution.
- (c) Input and unsupported issues cannot end in `human_resolved`.
- Provenance support requires cited source text. Bounding boxes are optional, and localization is reported separately.
- (d) How the current outcome is represented while analysis is stale stays **pending** with 008 (M7). On October 29 the owner approved a fixture-level null current outcome; the HTTP representation is still pending with 008.

PR #3 review follow-up (October 28, 2026): P2 now prints the source line number; demand and limits require validated, comparable quantities; outcome precedence is explicit (`rejected`, then `pending`, then accepted-analysis outcomes); price comparison requires both currencies to be known USD; safety gaps 25 and 26 are covered by planned development sequences AS10–AS14.

## Interface alignment status (October 29, 2026)

Checked against the delivered 005 data model and 006 migration assets after PR #3 merged. The evidence, with tables and constraints cited, is in [contract §17.4](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#174-alignment-against-delivered-005006-storage-recorded-2026-10-29). "Storage compatible" means the schema can hold the requirement. It is not owner sign-off: 005, 006, and 008 are unassigned in the backlog, and no owner agreement is recorded. No services enforce these behaviors yet.

| ID | Storage | Status after owner decisions | Runtime owner |
| --- | --- | --- | --- |
| M1 | Compatible | Capacities and `out_of_range` adopted for fixtures | 024, 048; HTTP decimals 008 |
| M2 | Compatible | Grouping, capacities, and identifier separation adopted; HTTP identifier exchange open with 008 | 024, 008 |
| M3 | Compatible (shape and immutability) | Batch-wide invalidation adopted and labeled (manifest §7.3) | 038, 041 |
| M4 | Compatible | — | 024 |
| M5 | Database role isolation compatible | — | 019 (files, models, held-out workflow), 042 |
| M6 | Compatible | — | 048, 040, 041 |
| M7 | Stored vocabulary compatible | Fixture null current outcome approved; **HTTP representation and enum names open with 008** | 039, 041 |
| M8 | Compatible | Occurrence and document key in references adopted | 024, 026, 039 |
| M9 | Compatible | HTTP retry interface pending 008 alignment with 022/027, blocking (contract §17.5) | 022, 027 |
| R1 | Compatible | Fixture-only A3 approved; product-wide authority 040 | 040, 039 |
| O1 | Neutral | Fixture-only TXT rule approved; product-wide support 024 | 024 |
| O3 | Compatible | — (adapter contracts are 024 work) | 024 |

These are 016 owner decisions. No external owner agreement is recorded. Remaining blockers:
- 008 alignment (formal backlog dependency, kept; OpenSpec task 4.1.3).
- Story-owner review of the contract and manifest, before task 4.3 can run.

The full list is in [contract §17.5](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#175-owner-decisions-and-remaining-alignment). Service mechanisms (stale-result rejection, decision concurrency/idempotency, persistence/recovery, label-access isolation) are owned by service tests in other stories and are not claimed by this story (contract §17.3).

## Verification

Recorded October 28, 2026, for documentation apply:

| Check | Result |
| --- | --- |
| `openspec validate define-synthetic-fixture-contract --strict` | Valid |
| `openspec validate --all --strict` | 5 passed, 0 failed |
| `python3 scripts/render_backlog.py --check` | Markdown matches JSON |
| `git diff --check`, plus a trailing-whitespace scan of new files | Clean |
| Local link and anchor check (contract, manifest, scenario draft, task files, change artifacts) | 0 issues |
| Manifest recount from enumerated rows | 69 cases (68 initial), 52 families, 20 batches, 13/55 initial outcomes, 84 runs, 14 steps, 35 assertions; held-out 18/15/3, 5/13, P1/P2 9/9 |
| Cross-reference check | All contract § references and manifest IDs resolve; held-out plan contains no concrete identifiers or amounts |

Recorded October 29, 2026, for the 005/006 alignment update. This was done on a follow-up branch from `main`, after PR #3 merged:

| Check | Result |
| --- | --- |
| `openspec validate define-synthetic-fixture-contract --strict` | Valid |
| `openspec validate --all --strict` | 10 passed, 0 failed |
| `python3 scripts/render_backlog.py --check` | Markdown matches JSON (backlog unchanged) |
| `git diff --check` | Clean |
| Local link and anchor check (contract, manifest, scenario draft, data model, task files and index, change artifacts) | 14 files, 0 issues |
| Cross-reference check | Every contract § reference, and every contract § cited from the task file, design, checklist, and data model, resolves; every manifest ID cited by the contract exists; every example identifier fits `app.source_id` |

The 005/006 test results cited in contract §17.4 come from their recorded evidence; this update ran no database or service tests. No migration, fixture, or service changed.

Recorded October 29, 2026, after applying the owner decisions (still uncommitted):

| Check | Result |
| --- | --- |
| `openspec validate define-synthetic-fixture-contract --strict` | Valid; checklist 15/18 (4.1, 4.1.3, 4.3 open) |
| `openspec validate --all --strict` | 10 passed, 0 failed |
| `python3 scripts/render_backlog.py --check` | Markdown matches JSON (backlog unchanged) |
| `git diff --check` | Clean |
| Local link and anchor check | 14 files, 0 issues |
| Cross-reference and recount | All contract § references resolve, and every manifest ID cited in the contract and in manifest §7.3 is defined. The manifest has 69 cases, 14 action steps, 38 assertions, and 6 held-out steps; only the assertion count changed (AT36–AT38). |
| Capacity review | Contract CSV examples and manifest values are within the adopted capacities; out-of-capacity literals are only the intended §5.4 examples; no development case exercises `out_of_range` |

Recorded October 29, 2026, after the correction pass (opaque document keys, identified replays, DC69 steps, boundary table; still uncommitted):

| Check | Result |
| --- | --- |
| `openspec validate define-synthetic-fixture-contract --strict` | Valid |
| `openspec validate --all --strict` | 10 passed, 0 failed |
| `python3 scripts/render_backlog.py --check` | Markdown matches JSON (backlog and 008 dependency unchanged) |
| `git diff --check` | Clean |
| Local link and anchor check | 14 files, 0 issues |
| Cross-reference and recount | All § references and cited manifest IDs resolve. Counts: 69 cases, 16 development steps (AS15–AS16 added), 6 held-out steps, 38 assertions. Every development step is in exactly one replay, and Q1 orders AS15 before AS12. Setup totals recomputed: 50 development, 33 held-out |
| Boundary table sanity | CB numeric rows re-derived from the §5.1 lexical rule, scale, and exclusive bounds; character-versus-byte length and the 2³¹−1 bound checked. These are documentation checks only; no adapter test exists or was run |

Recorded October 29, 2026, for the PR #4 review corrections:
- Fixed three inconsistencies: §5.5 domain wording now follows the field-specific domains (DC54 and zero tax, shipping, and discount stay valid); the M9 HTTP retry interface is consistently pending and blocking; the manifest §7.3 reevaluation explanation is corrected.
- Checks: strict change and all-item validation (10/10), backlog check, `git diff --check`, and the link/anchor check (14 files) all pass. Counts are unchanged.

Limitations:

- This is a documentation contract only; no generator, adapter, or harness exists.
- Remaining OpenSpec tasks 4.1 (alignment) and 4.3 (final gate) are open.
- Status stays In Progress until the contract §17.5 decisions are recorded, and must not move to Done before owner review.

## 008 interface handoff for owner review

Story 008 supplies a [concrete M2/M7/M9 mapping](../docs/architecture/xSyncrAI-HTTP-Contracts.md#016-alignment-handoff) with candidate schemas and executable examples. This is a delivered interface reference, not recorded owner agreement. Existing status, fixture decisions and alignment checkboxes remain unchanged.
