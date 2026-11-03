# xSyncrAI-016 — Define the synthetic scenario and label contract

| Field | Value |
| --- | --- |
| Status | Done (documentation deliverable; final review passed November 2, 2026 at commit `201ade6`) |
| Phase / scope | Phase 1 / MVP 1 core |
| Type / priority | Spike / P0 |
| Owner / estimate | Hao Huynh / Unestimated |
| Dependencies | xSyncrAI-005 (Done), xSyncrAI-008 (Done); contract-level alignment, not implementation. Storage checked against 005/006; the delivered 008 interface was accepted November 2, 2026, and release 2.0.0 the same day ([contract §17.6](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#176-acceptance-of-the-delivered-008-http-foundation-recorded-2026-11-02)). |
| OpenSpec change | [`define-synthetic-fixture-contract`](../openspec/changes/archive/2026-11-02-define-synthetic-fixture-contract/proposal.md) (archived November 2, 2026) |

## Objective

Produce fixture contract v0.1 and its manifest so stories 017, 018, 019, 024, 043, and 048 can proceed without inventing policy. [Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-016--define-the-synthetic-scenario-and-label-contract) is maintained from JSON.

## Confirmed decisions

Confirmed with the story owner during exploration on October 28, 2026. Details and alternatives are in the [design](../openspec/changes/archive/2026-11-02-define-synthetic-fixture-contract/design.md); requirements are in the change's [specs](../openspec/changes/archive/2026-11-02-define-synthetic-fixture-contract/specs/).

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
- November 2, 2026 (story owner): the delivered 008 business foundation 1.0.1 is accepted for fixture v0.1 after a cross-check; details in [contract §17.6](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#176-acceptance-of-the-delivered-008-http-foundation-recorded-2026-11-02) and design D15. This is Hao's acceptance of a delivered interface, not a new agreement by another person or story owner.
- November 2, 2026 follow-up (story owner): no delivered contract guarantees how `IntakeOccurrence.document_ids` corresponds to submitted files. This is recorded as the blocking gap B1 rather than a note, and the harness must not assume order ([contract §17.6](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#gap-b1-document-identity-mapping-closed-2026-11-02)). OpenSpec tasks 4.1, 4.1.3, and 4.3 are reopened.
- November 2, 2026, later (story owner): the reviewed 008 release 2.0.0 is accepted for its document mapping and citation interface, delivered on `main` in commit `7ce65d1fcfe974084cea2a2fdf6257c10d63054f`. B1 is closed by ordered, replay-stable `document_ids`, and CSV record and EML offset conventions are reconciled ([contract §17.6](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#176-acceptance-of-the-delivered-008-http-foundation-recorded-2026-11-02)). This does not approve inherited registration or verification functionality, or claim that runtime intake, persistence, or retries are implemented.

## Deliverables

- [Fixture contract v0.1](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md): schemas, value rules, identities, layouts, provenance, checks, rounding, receipt coverage, duplicates, decisions and outcomes, exception combinations, label schema, split boundaries, and an acceptance coverage matrix (§2).
- [Fixture manifest v0.1](../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md): 69 development invoice cases (68 initial plus one introduced by an action step), 1 file control, 16 action steps, and 38 assertions in 52 families and 20 batches (84 path runs); held-out plan of 18 cases, 15 families, 3 batches (5/13), and 6 action steps, structure only.
- The [business-scenario draft](../docs/product/xSyncrAI-MVP1-Business-Scenarios.md) links to the contract for the conventions it supersedes.

Enumerated counts differ from the design's planning targets (62 cases, 7 steps). Manifest §3 explains each difference. These counts are the reviewed v0.1 inventory.

## Reviewer decisions (October 28, 2026)

Decided by the story owner and recorded in the contract (§9, §10.1, §13, §14.3, §14.5) and specs:

- (a) An established incompatibility fails its compatibility check with an unsupported issue; dependent checks are `unable_to_evaluate`.
- (b) Uncertain duplicate detection prevents closure by an existing resolution.
- (c) Input and unsupported issues cannot end in `human_resolved`.
- Provenance support requires cited source text. Bounding boxes are optional, and localization is reported separately.
- (d) How the current outcome is represented while analysis is stale stays **pending** with 008 (M7). On October 29 the owner approved a fixture-level null current outcome. On November 2 the owner accepted the matching 008 `CaseState` representation (contract §17.6).

PR #3 review follow-up (October 28, 2026): P2 now prints the source line number; demand and limits require validated, comparable quantities; outcome precedence is explicit (`rejected`, then `pending`, then accepted-analysis outcomes); price comparison requires both currencies to be known USD; safety gaps 25 and 26 are covered by planned development sequences AS10–AS14.

## Interface alignment status (October 29, 2026; 008 rows updated November 2)

Checked against the delivered 005 data model and 006 migration assets after PR #3 merged. The evidence, with tables and constraints cited, is in [contract §17.4](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#174-alignment-against-delivered-005006-storage-recorded-2026-10-29). "Storage compatible" means the schema can hold the requirement. It is not owner sign-off: 005, 006, and 008 are unassigned in the backlog, and no owner agreement is recorded. No services enforce these behaviors yet.

| ID | Storage | Status after owner decisions | Runtime owner |
| --- | --- | --- | --- |
| M1 | Compatible | Capacities and `out_of_range` adopted; HTTP decimal strings accepted (008 1.0.1) | 024, 048 |
| M2 | Compatible | Grouping, capacities, and identifier separation adopted; keys exclude NUL; HTTP identifier exchange accepted; document identity mapping accepted (008 2.0.0) | 022, 024, 026, 027 |
| M3 | Compatible (shape and immutability) | Batch-wide invalidation adopted and labeled (manifest §7.3) | 038, 041 |
| M4 | Compatible | — | 024 |
| M5 | Database role isolation compatible | — | 019 (files, models, held-out workflow), 042 |
| M6 | Compatible | — | 048, 040, 041 |
| M7 | Stored vocabulary compatible | Fixture null current outcome approved; HTTP representation and enum names accepted (008 1.0.1) | 039, 041 |
| M8 | Compatible | Occurrence and document key in references adopted; `document_id` maps back to a document key by position (008 2.0.0); CSV and EML citation conventions reconciled | 024, 026, 039 |
| M9 | Compatible | HTTP retry identity, payload equality, and replay-stable `document_ids` accepted (008 2.0.0); runtime enforcement downstream | 022, 023, 027 |
| R1 | Compatible | Fixture-only A3 approved; product-wide authority 040 | 040, 039 |
| O1 | Neutral | Fixture-only TXT rule approved; product-wide support 024 | 024 |
| O3 | Compatible | — (adapter contracts are 024 work) | 024 |

These are 016 owner decisions. No external owner agreement is recorded. On November 2 the story owner's acceptance of the delivered interface closed the 008 items in M1, M2, M7, M8, and M9 (next section), and release 2.0.0 closed the remaining one, gap B1 (document identity mapping). **Remaining before Done:** the story owner's final review of the contract and manifest while the story is In Review.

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

Recorded November 2, 2026, for the 008 interface acceptance (branch `docs/016-align-008-http-foundation`, uncommitted):

| Check | Result |
| --- | --- |
| `openspec validate define-synthetic-fixture-contract --strict` | Valid; checklist 18/18. A first run failed on four requirements over 500 characters, so the new rules were split into separate requirements |
| `openspec validate --all --strict` | 14 passed, 0 failed |
| `python3 scripts/render_backlog.py --check` | Markdown matches JSON after the 016 status change only |
| `git diff --check` | Clean |
| Local link and anchor check (15 files) | 106 local links, 0 issues |
| § cross-references (contract, task file, design, checklist) | All resolve |
| 008 semantic validators (backend venv, pydantic) | All 40 published 1.0.1 examples match their declared validity. 16 fixture state rows (§14.4, including negative cases) behave as mapped. 17 key, identifier, and decimal boundary probes pass (NUL refused, canonical `"40"` and `"0"`, CB01–CB08 bounds). 5 EML header names and 24 fixture failure codes fit their wire types |
| Release comparison | The foundation in 1.0.1, 1.1.0, and 1.2.0 differs only in `info.version`; examples are byte-identical; no release file changed |
| `backend/.venv/bin/python scripts/contracts.py check` | **Not run.** The backend venv lacks `jsonschema` (`ModuleNotFoundError`), and nothing was installed. JSON Schema validation of examples was therefore not re-executed in this pass; 008's recorded evidence covers it |

No service, migration, dataset, Docker, commit, or push was involved.

Recorded November 2, 2026, for the follow-up review (same branch, uncommitted). After this review 016 is back to In Progress; the In Review move above is withdrawn:

| Check | Result |
| --- | --- |
| Search for a `document_ids` correspondence guarantee | None in the 008 maintained spec, archived design D8, HTTP guide, `foundation.py`, the 1.0.1 schema, or the examples. `app.documents` has no position column. Recorded as blocking gap B1 |
| Backend environment | Documented `make install` (`poetry install` from `poetry.lock`; lock check passed): 16 installs including `jsonschema` 4.26.0, 0 updates, 0 removals. A dry run confirmed this first; no tracked file changed |
| `backend/.venv/bin/python scripts/contracts.py check` | PASS (aggregate exporters, releases, and consumer provenance). No release snapshot changed |
| `openspec validate define-synthetic-fixture-contract --strict` | Valid; checklist 15/18 (4.1, 4.1.3, 4.3 reopened) |
| `openspec validate --all --strict` | 14 passed, 0 failed |
| `python3 scripts/render_backlog.py --check` | Matches; 016 is In Progress again, the same as the committed backlog |
| `git diff --check`; local links and anchors (15 files) | Clean; 109 links, 0 issues |

Recorded November 2, 2026, for the 2.0.0 alignment. The branch was fast-forwarded to `main` at `7ce65d1fcfe974084cea2a2fdf6257c10d63054f`; local changes were backed up and preserved, and only the HTTP guide overlapped, which merged cleanly. Uncommitted:

| Check | Result |
| --- | --- |
| Foundation 1.0.1 → 2.0.0, descriptions ignored | Only `IntakeOccurrence.document_ids.uniqueItems` and `info.version` differ. Changed components: `CsvLocation`, `EmlLocation`, `EvidenceReference`, `IntakeOccurrence` (descriptions; validators for distinct IDs and the EML slice length) |
| Examples 1.0.1 → 2.0.0 | 40 component example names unchanged; only `csv-evidence`, `same-hash-new-occurrence`, and `no-label-leak` changed (`record` 1 → 2); `retries.json` byte-identical; new `intake-mapping.json` (10 cases) and `citations.json` (16 cases) |
| 016 cross-check on 2.0.0 models | 16 §14.4 state rows, 17 key, identifier, and decimal probes, 5 EML header names, and 24 fixture failure codes behave as mapped; 0 mismatches. The header-name probe now uses a consistent slice (`end` 1 for `text_raw` `x`), as 2.0.0 requires |
| `backend/.venv/bin/python scripts/contracts.py check` | PASS (CURRENT 2.0.0) |
| `openspec validate define-synthetic-fixture-contract --strict` | Valid; checklist 18/18 |
| `openspec validate --all --strict` | 15 passed, 0 failed |
| `python3 scripts/render_backlog.py --check` | Matches after the 016 status change to In Review only |
| `git diff --check`; local links and anchors (15 files); § cross-references | Clean; 122 links, 0 issues; all resolve |

Limitations:

- This is a documentation contract only; no generator, adapter, or harness exists.
- OpenSpec checklist 18/18; the change is archived.
- Done covers the documentation deliverable only, the contract and manifest. No datasets, generator, adapters, intake persistence, retries, or reconciliation features are implemented by this story.
- Accepting the 008 interface verifies no runtime behavior. Retry handling, UUID mapping at intake, state derivation, and provenance validation remain with 022/023/027, 036/039/041, 024/026, and 043/048.

## 008 interface acceptance (November 2, 2026)

Hao Huynh, as story owner, accepted the interface choices delivered in [008 business foundation 1.0.1](../backend/contracts/releases/1.0.1/business-foundation.openapi.json), after cross-checking its schemas, 40 component examples, 11 retry rows, semantic validators, [guide](../docs/architecture/xSyncrAI-HTTP-Contracts.md#016-alignment-handoff), and maintained spec. This records the 016 owner's acceptance of a delivered interface. It is not a new agreement by another person, and 008's owner is unassigned. The full mapping is in [contract §17.6](../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#176-acceptance-of-the-delivered-008-http-foundation-recorded-2026-11-02).

- **Release:** the pointer names 1.2.0. The 1.1.0 and 1.2.0 foundation files differ from 1.0.1 only in `info.version`, and their examples are identical, so 016 cites 1.0.1. No immutable release was changed.
- **Reconciled:**
  - Keys exclude NUL (§4, §5.4, CB23).
  - Canonical wire decimals such as `"40"` match source `40.0000` by value; source text is kept separately, and display strings are not compared (§5.2, §16).
  - Fixture `occurrence_id` is renamed `occurrence_key`. Occurrence keys map to runtime UUIDs through the harness record without sending plan IDs or labels (§7.5, §7.6).
  - Retry scope and payload equality are recorded, separating agreed interface behavior from 022/023/027 runtime work.
- **Gap B1, document identity mapping: closed by 2.0.0.** The 1.0.1–1.2.0 releases defined `document_ids` only as an array. Release 2.0.0 (commit `7ce65d1`) states one distinct UUID per admitted file in submitted order, an identical list on replay, and distinct entries for same-named or byte-identical files. It adds `uniqueItems`, a validator, and 10 `intake-mapping.json` cases.
- **Citations reconciled by 2.0.0:**
  - CSV `record` counts the header as record 1, and the corrected examples cite `INV-007` at record 2.
  - EML body and header offsets are code points into the canonical body or the stored raw header value, and `text_raw` equals the slice.
  - Repeated headers are reported as ambiguous.

  These are checked by 16 `citations.json` cases; 016's own numbering is unchanged.

## Review and archive

- **Final review (November 2, 2026):** the story owner's final documentation review of the contract, manifest, specs, and task record passed at commit [`201ade6`](https://github.com/xSyncrAI/planning/commit/201ade67fc1717a683c2917871848fc4d0704572). The review was code and artifact inspection. The reviewer did not independently rerun service suites; the executed checks above are the recorded evidence.
- **Scope of Done:** fixture contract v0.1 and its manifest, the backlog acceptance for 016. No datasets, generator, adapters, intake persistence, retries, or reconciliation features are implemented by this story. Those remain with 017–019, 022–027, 038–043, and 048. Accepting 008 release 2.0.0 does not approve its inherited registration or verification functionality.
- **Archive:** [`2026-11-02-define-synthetic-fixture-contract`](../openspec/changes/archive/2026-11-02-define-synthetic-fixture-contract/proposal.md), with 18/18 tasks. Its three delta specs were synced as new maintained specifications, all passing strict validation: [synthetic-fixture-inputs](../openspec/specs/synthetic-fixture-inputs/spec.md) (22 requirements), [synthetic-fixture-expectations](../openspec/specs/synthetic-fixture-expectations/spec.md) (32), and [synthetic-dataset-evaluation](../openspec/specs/synthetic-dataset-evaluation/spec.md) (15). Archived artifact links were deepened by one level to resolve from the archive. No merge into `main` or branch deletion occurred.
