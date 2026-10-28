# xSyncrAI-016 — Define the synthetic scenario and label contract

| Field | Value |
| --- | --- |
| Status | In Progress (documentation apply; alignment pending) |
| Phase / scope | Phase 1 / MVP 1 core |
| Type / priority | Spike / P0 |
| Owner / estimate | Hao Huynh / Unestimated |
| Dependencies | xSyncrAI-005, xSyncrAI-008 (both To Do; contract-level alignment required) |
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

## Deliverables (draft)

- [Fixture contract v0.1](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md): schemas, value rules, identities, layouts, provenance, checks, rounding, receipt coverage, duplicates, decisions and outcomes, exception combinations, label schema, split boundaries, and an acceptance coverage matrix (§2).
- [Fixture manifest v0.1](../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md): 69 development invoice cases (68 initial plus one introduced by an action step), 1 file control, 14 action steps, and 35 assertions in 52 families and 20 batches (84 path runs); held-out plan of 18 cases, 15 families, 3 batches (5/13), and 6 action steps, structure only.
- The [business-scenario draft](../docs/product/xSyncrAI-MVP1-Business-Scenarios.md) links to the contract for the conventions it supersedes.

Enumerated counts differ from the design's planning targets (62 cases, 7 steps). Manifest §3 explains each difference. Counts stay provisional until review and alignment.

## Reviewer decisions (October 28, 2026)

Decided by the story owner and recorded in the contract (§9, §10.1, §13, §14.3, §14.5) and specs:

- (a) An established incompatibility fails its compatibility check with an unsupported issue; dependent checks are `unable_to_evaluate`.
- (b) Uncertain duplicate detection prevents closure by an existing resolution.
- (c) Input and unsupported issues cannot end in `human_resolved`.
- Provenance support requires cited source text. Bounding boxes are optional, and localization is reported separately.
- (d) How the current outcome is represented while analysis is stale stays **pending** with 008 (M7).

PR #3 review follow-up (October 28, 2026): P2 now prints the source line number; demand and limits require validated, comparable quantities; outcome precedence is explicit (`rejected`, then `pending`, then accepted-analysis outcomes); price comparison requires both currencies to be known USD; safety gaps 25 and 26 are covered by planned development sequences AS10–AS14.

## Interface alignment status

No agreement has been recorded with the owners. Every item below is **pending**. [Contract §17](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#17-open-dependencies) states the required behavior for each and leaves the mechanism to the owner. Mike-owned items (005/006) are a subset: items owned by 008, 019, 022, 024, 027, and 040 are coordinated separately and remain open regardless of Mike's answers.

| ID | Item | Owner | Status |
| --- | --- | --- | --- |
| M1 | Numeric precision/range | 005 (Mike) | Pending |
| M2 | ID formats, source ID vs UUID, physical uniqueness | 005 (Mike), 008 | Pending |
| M3 / M6 | Snapshot contents; stable issue identity | 005 (Mike) | Pending |
| M4 | `item_code` retained on PO lines and invoice lines | 005 (Mike) | Pending |
| M5 | Label, manifest, and seed storage/access boundary | 006 (Mike), 019 | Pending |
| M7 | Result/processing/freshness/outcome enums; decimal strings | 008 | Pending |
| M8 | Provenance storage (bounding boxes optional) | 005 (Mike) | Pending |
| M9 | Idempotent intake occurrences | 005 (Mike), 022, 027 | Pending |
| R1 | Reviewer authority and scoped resolution/rejection | 040 | Pending |
| O1 / O3 | TXT email support; CSV/EML adapter contracts | 024 | Pending |

Service mechanisms (stale-result rejection, decision concurrency/idempotency, persistence/recovery, label-access isolation) are owned by service tests in other stories and are not claimed by this story (contract §17.3).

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

Limitations:

- This is a documentation contract only; no generator, adapter, or harness exists.
- Remaining OpenSpec tasks 4.1 (alignment) and 4.3 (final gate) are open.
- Status stays In Progress until alignment is recorded, and must not move to Done before owner review.
