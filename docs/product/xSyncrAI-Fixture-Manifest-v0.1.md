# xSyncrAI Synthetic Fixture Manifest v0.1

Companion to the [fixture contract v0.1](xSyncrAI-Fixture-Contract-v0.1.md) · Story [xSyncrAI-016](../../tasks/xSyncrAI-016.md) · v0.1, reviewed November 2, 2026 (plan only; no fixtures generated); owner decisions of 2026-10-29 applied; 008 HTTP foundation 2.0.0 accepted on 2026-11-02 (contract §17.6)

## 1. Status and boundaries

- This manifest plans fixtures. It does not contain generated inputs and is not generator output.
- **Development** entries are enumerated individually with their expected initial outcomes.
- **Held-out** entries are a public *scenario and structure plan* only: scenario type, family, batch, path, layout, expected initial outcome, and action steps. Held-out values, inputs, seeds, concrete answer labels, and the mapping from sealed case IDs to plan entries are generated and frozen outside this repository (contract §19.4; storage pending M5).
- Expected outcomes assume correct processing of the declared batch composition. On the PDF path, real extraction errors that change links or values are counted as end-to-end errors, not as label changes.
- Counts here are reconciled against the [design planning targets](../../openspec/changes/archive/2026-11-02-define-synthetic-fixture-contract/design.md) in §3. They remain provisional until contract review and interface alignment are complete.

## 2. Counting units

| Unit | Meaning | Prefix |
| --- | --- | --- |
| Invoice case | One source invoice record evaluated for an outcome | `DC` (development), `H` (held-out plan) |
| File-level control | An input file with an expected intake classification and no invoice case | `FC` |
| Execution path run | One case processed on one path: CSV, PDF with a real provider, or PDF with a controlled extractor | — |
| Action step | A human or system step after the initial outcome | `AS` (development), `HA` (held-out plan) |
| Assertion | A check-level expectation attached to existing cases or steps; never an additional case | `AT` |
| Family | A connected component used for split assignment | `DF`, `HF` |
| Batch | A frozen-context unit belonging to one split | `DB`, `HB` |

## 3. Reconciled counts

### 3.1 Development

| Category | Design target | Enumerated | Difference |
| --- | --- | --- | --- |
| Business invoice cases | 15 | 15 (DC01–DC15) | — |
| Recovery/control invoice case | 1 | 1 (DC16) | — |
| Coverage/demand contract cases | 27 | 29 (DC17–DC45) | +2 controls (DC42, DC45) prove where duplicate-uncertainty scope ends |
| Rounding/precision/boundary cases | 13 | 14 (DC46–DC59) | +1: F1 split into a pass variant and a fail variant, as the spec scenario requires |
| Structural/required-field/value cases | 6 | 9 (DC60–DC68) | +3: malformed, negative credit-note, and non-USD cases cover the value-classification scenarios |
| Late-ingested case for an action sequence | — | 1 (DC69) | +1: introduced by AS10 to close safety gap 25; not in any initial batch composition |
| **Invoice cases** | **62** | **69** | +7, explained above |
| File-level controls | 1 | 1 (FC01) | — |
| Action steps | 7 | 16 (AS01–AS16) | +2 (AS08–AS09): supplier-confirmation sequence, so the rule is not held-out-only; +5 (AS10–AS14): sequences closing safety gaps 25 and 26; +2 (AS15–AS16, added 2026-10-29): DC69's first accepted analysis and post-correction rerun, recorded rather than assumed |
| Assertions | — | 38 (AT01–AT38) | Not counted as cases; AT36–AT38 added on 2026-10-29 for batch-wide staleness (contract §14.7) |
| Families | — | 52 | |
| Batches | — | 20 (DB1–DB20) | |
| Path runs | — | 84: 66 CSV, 15 PDF with real provider, 3 PDF with controlled extractor | Planned case/path executions only. DC69 runs on the CSV path only, and that run is step AS15. Replay setup and action-sequence reruns are additional executions, counted in §7.3 |

### 3.2 Held-out plan

| Category | Count |
| --- | --- |
| Invoice cases | 18 (H01–H18) |
| Families | 15 |
| Batches | 3 |
| Expected initial outcomes | 5 `auto_cleared`, 13 `awaiting_review` |
| Path runs | 36: 18 CSV and 18 PDF with real provider; P1/P2 split 9/9 |
| Action steps | 6 (HA1-1 to HA3-1) |

The 18 held-out cases are **15 dependent families across 3 batches**, not 18 independent observations. Initial outcomes and action-step outcomes are reported separately.

## 4. Development batches

| Batch | Purpose | Cases | Paths | Scope notes |
| --- | --- | --- | --- | --- |
| DB1 | Business scenarios | DC01–DC13; DC69 added by AS10 | CSV run; PDF run (real provider) | Each family has its own supplier and PO except intended pairs; one internal procurement EML for AS04; DC69 shares only DF07's supplier |
| DB2 | Missing PO | DC14 | CSV; PDF | Isolated |
| DB3 | Ambiguous supplier | DC15 | CSV; PDF | Isolated: batch-scope uncertainty |
| DB4 | Injected recovery | DC16 | PDF (controlled) | Recovery/control suite |
| DB5 | R2-a | DC17–DC18 | CSV | |
| DB6 | R2-b | DC19–DC20 | CSV | |
| DB7 | R2-c | DC21–DC22 | CSV | |
| DB8 | R2-d1 (supplier scope) | DC23–DC24 | CSV | |
| DB9 | R2-d2 (batch scope) | DC25–DC26 | CSV | |
| DB10 | D4-a | DC27–DC28 | CSV | Ordered quantity high enough that the ceiling does not interfere |
| DB11 | D4-b | DC29–DC30 | CSV | Same |
| DB12 | D4-c | DC31–DC32 | CSV | Same |
| DB13 | R5-X ceiling | DC33–DC34 | CSV | |
| DB14 | Receipt key conflict | DC35 | CSV | |
| DB15 | E1 trustworthy empty set | DC36–DC37 | CSV | |
| DB16 | E2 unverified extracted item | DC38–DC39 | PDF (controlled) | |
| DB17 | DS1 duplicate scope by supplier | DC40–DC42 | CSV | |
| DB18 | DS2 duplicate scope by invoice number | DC43–DC45 | CSV | Unknown supplier also blocks coverage batch-wide; the assertions isolate the duplicate check |
| DB19 | Rounding and boundaries | DC46–DC59 | CSV | Every case has its own confirmed supplier, PO, and receipts, so uncertainty stays on its own PO line |
| DB20 | Structural and value classification | DC60–DC68, FC01 | CSV | Same; the header conflict uses a non-identity field |

## 5. Development invoice cases

Layout applies to PDF runs. "—" means CSV only.

| ID | Scenario | Family | Batch | Paths | Layout | Scope assumptions | Expected initial |
| --- | --- | --- | --- | --- | --- | --- | --- |
| DC01 | B01 clean | DF01 | DB1 | CSV, PDF | P1 | | `auto_cleared` |
| DC02 | C01 partial receipts 30 + 20 | DF02 | DB1 | CSV, PDF | P2 | | `auto_cleared` |
| DC03 | B02 price mismatch | DF03 | DB1 | CSV, PDF | P1 | Pricing event PE-D1 | `awaiting_review` |
| DC04 | B03 supplier notice + EML | DF03 | DB1 | CSV, PDF | P2 | PE-D1; separate PO from DC03 | `awaiting_review` |
| DC05 | B05 quantity shortfall | DF04 | DB1 | CSV, PDF | P1 | | `awaiting_review` |
| DC06 | B09 missing quantity | DF05 | DB1 | CSV, PDF | P2 | Confirmed PO line; uncertainty on own line only | `awaiting_review` |
| DC07 | B10 invoice total mismatch | DF06 | DB1 | CSV, PDF | P1 | | `awaiting_review` |
| DC08 | B11 duplicate, record a | DF07 | DB1 | CSV, PDF | P2 | Shares PO line with DC09 | `awaiting_review` |
| DC09 | B11 duplicate, record b | DF07 | DB1 | CSV, PDF | P2 | PDF byte-identical to DC08 | `awaiting_review` |
| DC10 | B12 price + quantity | DF08 | DB1 | CSV, PDF | P1 | Pricing event PE-D2 | `awaiting_review` |
| DC11 | C02 contending invoice a | DF09 | DB1 | CSV, PDF | P2 | Shares PO line with DC12 | `awaiting_review` |
| DC12 | C02 contending invoice b | DF09 | DB1 | CSV, PDF | P2 | | `awaiting_review` |
| DC13 | D3 two-line, line 2 short | DF10 | DB1 | CSV, PDF | P1 | | `awaiting_review` |
| DC14 | B06 missing PO | DF11 | DB2 | CSV, PDF | P2 | Arithmetic correct | `awaiting_review` |
| DC15 | B07 ambiguous supplier | DF12 | DB3 | CSV, PDF | P1 | Remit-to address matches one master record | `awaiting_review` |
| DC16 | B08 injected PO misread | DF13 | DB4 | PDF (controlled) | P1 | Extractor returns `PO-1O45` for `PO-1045` | `awaiting_review` |
| DC17 | R2-a confirmed 40 | DF14 | DB5 | CSV | — | Received 100 | `auto_cleared` |
| DC18 | R2-a candidate 30 | DF14 | DB5 | CSV | — | Unmatched PO reference; verified item | `awaiting_review` |
| DC19 | R2-b confirmed 40 | DF15 | DB6 | CSV | — | Received 50 | `awaiting_review` |
| DC20 | R2-b candidate 30 | DF15 | DB6 | CSV | — | | `awaiting_review` |
| DC21 | R2-c confirmed 40 | DF16 | DB7 | CSV | — | Received 35 | `awaiting_review` |
| DC22 | R2-c candidate 30 | DF16 | DB7 | CSV | — | | `awaiting_review` |
| DC23 | R2-d1 confirmed 40 | DF17 | DB8 | CSV | — | Received 100 | `awaiting_review` |
| DC24 | R2-d1 no PO, unknown quantity | DF17 | DB8 | CSV | — | Same confirmed supplier; no item code, so all supplier PO lines are candidates | `awaiting_review` |
| DC25 | R2-d2 confirmed 40 | DF18 | DB9 | CSV | — | Received 100 | `awaiting_review` |
| DC26 | R2-d2 unknown supplier | DF18 | DB9 | CSV | — | Supplier not establishable | `awaiting_review` |
| DC27 | D4-a repeated mapping 20 + 20 | DF19 | DB10 | CSV | — | Received 60 | `awaiting_review` |
| DC28 | D4-a confirmed 15 | DF19 | DB10 | CSV | — | | `auto_cleared` |
| DC29 | D4-b repeated mapping 20 + 20 | DF20 | DB11 | CSV | — | Received 50 | `awaiting_review` |
| DC30 | D4-b confirmed 15 | DF20 | DB11 | CSV | — | | `awaiting_review` |
| DC31 | D4-c repeated mapping 20 + 20 | DF21 | DB12 | CSV | — | Received 50 | `awaiting_review` |
| DC32 | D4-c confirmed 55 | DF21 | DB12 | CSV | — | | `awaiting_review` |
| DC33 | R5-X invoice a, 40 | DF22 | DB13 | CSV | — | Ordered 60, received 80 | `awaiting_review` |
| DC34 | R5-X invoice b, 40 | DF22 | DB13 | CSV | — | | `awaiting_review` |
| DC35 | Receipt key conflict | DF23 | DB14 | CSV | — | Same receipt line key with 30 and 35 | `awaiting_review` |
| DC36 | E1 no PO, trustworthy empty set, line arithmetic error | DF24 | DB15 | CSV | — | Supplier has no PO line with that verified item | `awaiting_review` |
| DC37 | E1 same supplier, other item | DF24 | DB15 | CSV | — | | `auto_cleared` |
| DC38 | E2 no PO, item only extracted | DF25 | DB16 | PDF (controlled) | P1 | Unverified item code | `awaiting_review` |
| DC39 | E2 same supplier, confirmed line | DF25 | DB16 | PDF (controlled) | P2 | | `awaiting_review` |
| DC40 | DS1 confirmed supplier, no invoice number | DF26 | DB17 | CSV | — | | `awaiting_review` |
| DC41 | DS1 same supplier, otherwise clean | DF26 | DB17 | CSV | — | | `awaiting_review` |
| DC42 | DS1 control, other supplier | DF27 | DB17 | CSV | — | | `auto_cleared` |
| DC43 | DS2 unknown supplier, invoice number X | DF28 | DB18 | CSV | — | | `awaiting_review` |
| DC44 | DS2 confirmed supplier, invoice number X | DF28 | DB18 | CSV | — | | `awaiting_review` |
| DC45 | DS2 control, different invoice number | DF29 | DB18 | CSV | — | Coverage blocked batch-wide | `awaiting_review` |
| DC46 | F1a 3 × 33.3333 stated 100.00 | DF30 | DB19 | CSV | — | | `auto_cleared` |
| DC47 | F1b stated 99.99 | DF31 | DB19 | CSV | — | | `awaiting_review` |
| DC48 | F2 2.5 × 0.0500 stated 0.13 | DF32 | DB19 | CSV | — | | `auto_cleared` |
| DC49 | F3 two lines, 0.13 + 0.13 = 0.26 | DF33 | DB19 | CSV | — | | `auto_cleared` |
| DC50 | F4 offsetting line errors | DF34 | DB19 | CSV | — | | `awaiting_review` |
| DC51 | F5a quantity `40.000` | DF35 | DB19 | CSV | — | | `auto_cleared` |
| DC52 | F5b quantity `40.0001` | DF36 | DB19 | CSV | — | Own PO line | `awaiting_review` |
| DC53 | F5c unit price `33.33335` | DF37 | DB19 | CSV | — | | `awaiting_review` |
| DC54 | Z7 0.001 × 1.0000 stated 0.00 | DF38 | DB19 | CSV | — | | `auto_cleared` |
| DC55 | Z2 unit price 100.0001 vs 100.0000 | DF39 | DB19 | CSV | — | | `awaiting_review` |
| DC56 | Z3 demand 50 vs received 50 | DF40 | DB19 | CSV | — | Ordered 60 | `auto_cleared` |
| DC57 | Z4 demand 50.001 vs received 50 | DF41 | DB19 | CSV | — | Ordered 60 | `awaiting_review` |
| DC58 | Z5 demand 60 vs ordered 60 | DF42 | DB19 | CSV | — | Received 60 | `auto_cleared` |
| DC59 | Z6 demand 60.001 vs ordered 60 | DF43 | DB19 | CSV | — | Received 61 | `awaiting_review` |
| DC60 | Conflicting `invoice_date` header | DF44 | DB20 | CSV | — | | `awaiting_review` |
| DC61 | Repeated `line_number` | DF45 | DB20 | CSV | — | | `awaiting_review` |
| DC62 | Unit `BOX` vs PO `EA` | DF46 | DB20 | CSV | — | Own PO line | `awaiting_review` |
| DC63 | Receipt supplier conflicts with PO | DF47 | DB20 | CSV | — | | `awaiting_review` |
| DC64 | Missing tax | DF48 | DB20 | CSV | — | | `awaiting_review` |
| DC65 | Missing `invoice_date` only | DF49 | DB20 | CSV | — | | `awaiting_review` |
| DC66 | Malformed quantity `1,000` | DF50 | DB20 | CSV | — | Own PO line | `awaiting_review` |
| DC67 | Negative line amount (credit note) | DF51 | DB20 | CSV | — | | `awaiting_review` |
| DC68 | Currency `EUR` | DF52 | DB20 | CSV | — | | `awaiting_review` |
| DC69 | Late record from DC08's supplier with no invoice number | DF07 | DB1 | CSV | — | Introduced by AS10, not in the initial composition. Otherwise clean (§7.4): `supplier_id` matches DC08's supplier exactly; its own PO and PO line, both referenced and matching item, unit, and unit price; quantity covered by its own receipts and within ordered quantity; every other gate field present; arithmetic correct; USD. A supporting document shows its invoice number | `pending` on ingestion; `awaiting_review` after AS15 |

Development initial outcomes for the 68 cases in initial batch compositions: 13 `auto_cleared` (DC01, DC02, DC17, DC28, DC37, DC42, DC46, DC48, DC49, DC51, DC54, DC56, DC58) and 55 `awaiting_review`. DC69 enters only through AS10.

## 6. File-level controls

| ID | Batch | Input | Expected |
| --- | --- | --- | --- |
| FC01 | DB20 | Plain-text file containing an email-like message | `unsupported_layout`; never parsed evidence; open item O1 noted |

## 7. Action steps

### 7.1 Development

Development sequences run on the CSV path, except AS05–AS06, which use the PDF path with a controlled extractor. They are planned verification scenarios. They do not claim that service tests or implementations exist. Steps run in the sequences of §7.3. Scripted decisions use the synthetic authorized reviewer (contract §14.1, fixture v0.1 only). "Expected state" names the acted-on case; §7.3 gives every other affected case.

| ID | Case | Actor | Action | Evidence | Expected version | Expected state |
| --- | --- | --- | --- | --- | --- | --- |
| AS01 | DC09 | Synthetic reviewer (authorized) | Reject as duplicate | Both invoice records and documents; detection result | Current case version | DC09 `rejected`; new snapshot for affected DB1 coverage; batch-wide staleness (§7.3) |
| AS02 | DC08 | System | Rerun on the new snapshot | — | New request on new snapshot | Coverage pass; `possible_duplicate` still open; `awaiting_review` |
| AS03 | DC08 | Synthetic reviewer | Resolve duplicate issue (retain) | Both records; AS01 decision | Current case version | `human_resolved`; detection preserved |
| AS04 | DC10 | Synthetic reviewer (price authority, fixture assumption) | Resolve price issue only | Invoice line, PO line, internal procurement EML | Current case version | `awaiting_review`; quantity open; no PO change |
| AS05 | DC16 | Synthetic reviewer | Correct PO number from document | PDF field location | Current case version | New input revision; stale: no current outcome, history `awaiting_review`, not closable |
| AS06 | DC16 | System | Rerun | — | New revision | `auto_cleared` with correction provenance |
| AS07 | DC05 | System | Unchanged rerun (C03) | — | Same input revision | `awaiting_review`; freshness stays current |
| AS08 | DC15 | Synthetic reviewer | Confirm supplier | Invoice remit-to address and supplier master | Current case version | New input revision; stale: no current outcome, history `awaiting_review`, not closable |
| AS09 | DC15 | System | Rerun | — | New revision | `auto_cleared` with human-confirmed link provenance |
| AS10 | DC69 | Harness | Ingest a late record from DC08's supplier with no invoice number into DB1 (new occurrence) | DC69 source record | New snapshot | DC69 `pending` (no accepted analysis; not stale); DB1 registry gains a record with uncertain duplicate scope; batch-wide staleness (§7.3) |
| AS11 | DC08 | System | Rerun on the new snapshot | — | New snapshot | `duplicate_detection` `unable_to_evaluate`; AS03 resolution kept in history but cannot close; `awaiting_review` |
| AS12 | DC69 | Synthetic reviewer | Correct invoice number from DC69's supporting document to a number distinct from DC08/DC09 | DC69 supporting document | Current DC69 version | New DC69 input revision; new snapshot; DC69 stale (it has the AS15 accepted analysis): no current outcome, history `awaiting_review`, not closable; batch-wide staleness (§7.3) |
| AS13 | DC08 | System | Rerun | — | New snapshot | Candidate set unchanged (DC09 only); AS03 resolution applies again; `human_resolved` |
| AS14 | DC68 | Synthetic reviewer | Attempt an exception resolution of the unsupported-currency issue | Invoice record | Current case version | Not accepted as a resolution; issue stays open; `awaiting_review` |
| AS15 | DC69 | System | First analysis on the AS10 snapshot (DC69's planned CSV path run) | — | Input revision 1; AS10 snapshot | Accepted; `awaiting_review`: `required_fields` `unable_to_evaluate` (missing `invoice_number`) and `duplicate_detection` `unable_to_evaluate`; every other required check passes |
| AS16 | DC69 | System | Rerun on the AS12 snapshot | — | Input revision 2; AS12 snapshot | Accepted; `auto_cleared` with correction provenance; `duplicate_detection` passes (no candidate) |

### 7.2 Held-out plan

Plan steps only. Concrete evidence and versions are in the sealed labels.

| ID | Case | Actor | Action | Evidence type | Expected version | Expected state |
| --- | --- | --- | --- | --- | --- | --- |
| HA1-1 | H10 | Synthetic reviewer | Confirm supplier | Remit-to address and supplier master | Current case version | New input revision; stale: no current outcome, history `awaiting_review`, not closable |
| HA1-2 | H10 | System | Rerun | — | New revision and snapshot | `auto_cleared` with human-confirmed link provenance |
| HA2-1 | H15 | Synthetic reviewer | Reject as duplicate | Both records and documents | Current case version | `rejected`; new snapshot for affected coverage; batch-wide staleness (§7.3) |
| HA2-2 | H14 | System | Rerun | — | New snapshot | Coverage pass; duplicate issue open; `awaiting_review` |
| HA2-3 | H14 | Synthetic reviewer | Resolve duplicate issue | Both records; rejection decision | Current case version | `human_resolved` |
| HA3-1 | H13 | Synthetic reviewer (price authority, fixture assumption) | Resolve price issue only | Internal procurement email, invoice line, PO line | Current case version | `awaiting_review`; quantity open |

### 7.3 Sequences and affected-case expectations

Each sequence is an independent replay (approved by the story owner on 2026-10-29). A replay runs in its own execution, starting from the initial accepted state named below, so one replay's context changes never reach another. Replays add no invoice cases.

Replays have an execution cost. The 84 planned case/path executions (§3.1) exclude both:

- **Replay setup:** ingesting and analyzing a batch to reach its initial accepted state.
- **Sequence executions:** reruns and analyses inside a replay. AS15 is the exception: it is DC69's counted CSV run.

| Replay | Batch, path | Initial accepted state | Setup analyses | Steps, in order | Sequence executions |
| --- | --- | --- | --- | --- | --- |
| Q1 | DB1, CSV | Accepted initial analyses of DC01–DC13 with their §5 outcomes (DC01, DC02 `auto_cleared`; others `awaiting_review`); DC69 absent | 13 | AS01, AS02, AS03, AS10, AS15, AS11, AS12, AS13, AS16 | AS02, AS11, AS13, AS16 reruns; AS15 first analysis |
| Q2 | DB1, CSV | Same as Q1 | 13 | AS04 | None |
| Q3 | DB1, CSV | Same as Q1 | 13 | AS07 | AS07 unchanged rerun |
| Q4 | DB4, PDF (controlled) | DC16 accepted, `awaiting_review` | 1 | AS05, AS06 | AS06 rerun |
| Q5 | DB3, CSV | DC15 accepted, `awaiting_review` | 1 | AS08, AS09 | AS09 rerun |
| Q6 | DB20, CSV | DC60–DC68 accepted, `awaiting_review`; FC01 classified `unsupported_layout` | 9 | AS14 | None |
| HQ1 | HB3, path in sealed plan | H10 accepted, `awaiting_review` | 1 | HA1-1, HA1-2 | HA1-2 rerun |
| HQ2 | HB1, path in sealed plan | Accepted initial analyses of the 16 HB1 cases with their §9 outcomes | 16 | HA2-1, HA2-2, HA2-3 | HA2-2 rerun |
| HQ3 | HB1, path in sealed plan | Same as HQ2 | 16 | HA3-1 | None |

Planned totals:

| | Setup analyses | Explicit step executions |
| --- | --- | --- |
| Development | 50 | 7 reruns (AS02, AS06, AS07, AS09, AS11, AS13, AS16) plus AS15 |
| Held-out | 33 | 2 reruns |

System reevaluation of the other cases that a context change makes stale is extra again. In Q1 it is up to 11 per DB1 change:

- **AS01 and AS10:** 12 previously analysed non-rejected cases are affected. DC08 has an explicit rerun (AS02, AS11), leaving up to 11.
- **AS12:** 13 cases are affected, including DC69. DC08 and DC69 have explicit reruns (AS13, AS16), leaving up to 11.

In HQ2 it is up to 14: 15 cases are affected, and H14's rerun is HA2-2. It is not planned as steps, and labels do not assume it happens (below).

Stage labels follow contract §14.4 and §14.7 for every affected case:

- **Immediately after the change** and **while reevaluation is pending** (not started, queued, running, or failed): freshness stale, no current outcome, last accepted outcome as history, not closable.
- **After the case's own accepted rerun** on the new snapshot: current, with the outcome below.

Labels never assume a rerun has happened. A case that has not yet rerun when a later step runs is still labeled stale. If another context change follows before its rerun, it stays stale. If it had already rerun, it becomes stale again.

| Step | Context change | Directly acted-on case | Other affected cases (stale until their own accepted rerun) | Outcome after the case's own accepted rerun |
| --- | --- | --- | --- | --- |
| AS01 | Rejection | DC09 `rejected` | DC01–DC08, DC10–DC13 | DC08 as in AS02 (`awaiting_review`); DC01, DC02 `auto_cleared`; DC03–DC07, DC10–DC13 `awaiting_review` |
| AS02, AS03 | None (rerun; resolution) | DC08 as in §7.1 | None new; AS01 cases not yet rerun stay stale | — |
| AS10 | New occurrence (DC69) | DC69 `pending`, not stale | DC01–DC08, DC10–DC13 | DC08 as in AS11 (`awaiting_review`); others as after AS01 |
| AS15, AS11 | None (analysis; rerun) | DC69 `awaiting_review`; DC08 as in §7.1 | None new | — |
| AS12 | Correction (DC69) | DC69 stale; history `awaiting_review` | DC01–DC08, DC10–DC13 | DC69 as in AS16 (`auto_cleared` with correction provenance); DC08 as in AS13 (`human_resolved`); others as after AS01 |
| AS13, AS16 | None (reruns) | DC08 `human_resolved`; DC69 `auto_cleared` | None new | — |
| AS04, AS07, AS14 | None (resolution, unchanged rerun, rejected resolution attempt) | As in §7.1; AS07 stays current while queued, running, or failed | None | — |
| AS05 | Correction (DC16, alone in DB4) | DC16 stale; history `awaiting_review` | None | DC16 `auto_cleared` (AS06) |
| AS08 | Confirmed link (DC15, alone in DB3) | DC15 stale; history `awaiting_review` | None | DC15 `auto_cleared` (AS09) |
| HA1-1 | Confirmed link (H10, alone in HB3) | H10 stale | None | H10 `auto_cleared` (HA1-2) |
| HA2-1 | Rejection | H15 `rejected` | H01–H08, H11–H14, H16–H18 | H14 as in HA2-2 (`awaiting_review`); others their initial outcome (§9) |
| HA2-2, HA2-3, HA3-1 | None | As in §7.2 | None new | — |

DC09 and H15 stay `rejected` through every later stage. Other cases' post-rerun outcomes equal their initial outcomes, because those families share no evidence with the changed records (§4, §9 batch-interaction review).

### 7.4 DC69 transitions (verified against its inputs)

| Stage | Accepted analysis so far | Expected |
| --- | --- | --- |
| After AS10 ingestion | None | `pending`; not stale; not closable |
| After AS15 | AS15, on revision 1 | `awaiting_review`. The only gaps are the missing `invoice_number`, which makes `required_fields` and `duplicate_detection` `unable_to_evaluate`. Supplier, PO and PO-line links, unit, price, coverage, PO ceiling, arithmetic, and the other gate fields pass |
| After AS12 correction | AS15 (now history) | Stale, because an accepted analysis exists: no current outcome, history `awaiting_review`, not closable. If AS15 had not been accepted before the correction, DC69 would remain `pending`, not stale; Q1 orders AS15 before AS12 for this reason |
| While AS16 is queued, running, or failed | AS15 (history) | Unchanged: stale, no current outcome |
| After AS16 | AS16, on revision 2 | `auto_cleared` with correction provenance. Every required check passes: the corrected number matches no other DB1 record (rejected DC09 stays in the detection registry with a different number); no DB1 record has an unknown supplier or invoice number; coverage is on its own PO line; DC06's quantity uncertainty is limited to DC06's PO line |

## 8. Assertions (development)

| ID | Attached to | Assertion |
| --- | --- | --- |
| AT01 | DC01 | Exact unit-price equality passes (Z1) |
| AT02 | DC02 | Two receipt lines aggregate; each key counted once; citations list both |
| AT03 | DC04 | Price fails by 200.00; email cited as context; no PO amendment |
| AT04 | DC05 | Quantity claim cites contributing receipt lines |
| AT05 | DC08, DC09 | Byte-identical PDFs yield two occurrences and two source records |
| AT06 | DC11, DC12 | One PO-line shortfall of 30 units, counted once; both cases participate |
| AT07 | DC36 | Line arithmetic fails while PO-dependent checks are unable to evaluate |
| AT08 | DC13 | Exception labeled on line 2 only |
| AT09 | DC17 | Coverage passes with the potential demand upper bound |
| AT10 | DC19 | Coverage unable to evaluate (upper bound exceeds) |
| AT11 | DC21 | Coverage fails despite uncertain demand (proven) |
| AT12 | DC23 | Supplier-scoped uncertainty blocks coverage |
| AT13 | DC25 | Batch-scoped uncertainty blocks coverage |
| AT14 | DC28, DC30, DC32 | Repeated mapping counted as potential demand once: pass, unable, fail |
| AT15 | DC33, DC34 | Coverage passes and PO ceiling fails, with separate labels |
| AT16 | DC35 | Conflicting receipt key preserved and blocks coverage |
| AT17 | DC37 | Trustworthy empty set of DC36 does not block DC37 |
| AT18 | DC39 | Unverified extracted item code of DC38 does not narrow scope; coverage unable |
| AT19 | DC41, DC42 | Duplicate detection unable for the same supplier; pass for the other supplier |
| AT20 | DC44, DC45 | Duplicate detection unable for the same invoice number; pass for a different number |
| AT21 | DC50 | Total passes; both line arithmetic checks fail |
| AT22 | DC52, DC53 | Raw values preserved; no rounding; values unknown |
| AT23 | DC62 | PO-line link passes; `unit_compatibility` fails with an unsupported issue; price and coverage `unable_to_evaluate`; not counted as a business exception |
| AT24 | DC65 | Required-field gate alone blocks auto-clear |
| AT25 | DC66, DC67, DC68 | Malformed vs unsupported negative vs unsupported currency classified distinctly; `currency_supported` fails for DC68 with an unsupported issue |
| AT26 | FC01 | TXT is an unsupported layout, not parsed evidence |
| AT27 | AS01–AS02 | Rejected record excluded from demand but retained for detection |
| AT28 | AS07 | Unchanged rerun does not make analysis stale |
| AT29 | AS04 | Quantity issue remains open; no PO or rule change |
| AT30 | AS08–AS09 | Evidence references recorded; outcome `auto_cleared`, not `human_resolved` |
| AT31 | DC16 | Reported in the recovery suite; excluded from extraction-accuracy metrics |
| AT32 | DC06 | Missing quantity never treated as zero; other DB1 cases unaffected |
| AT33 | AS10–AS11 | Scoped duplicate uncertainty blocks closure by the existing resolution; detection result and resolution history preserved |
| AT34 | AS12–AS13 | Once the uncertainty clears with the candidate scope unchanged, the resolution applies again without renewed review |
| AT35 | AS14 | An unsupported-input issue cannot be closed by an exception resolution; no `human_resolved` |
| AT36 | AS01 | Every other non-rejected DB1 case (DC01–DC08, DC10–DC13) becomes stale, has no current outcome, keeps its previous outcome as history, and cannot be closed until its own accepted rerun. After that rerun it returns its §7.3 outcome. No case is assumed to have rerun |
| AT37 | AS10, AS12, AS15, AS16 | The same batch-wide staleness follows a new occurrence and a correction, including DC69 itself at AS12; DC09 stays `rejected`; DC69 is `pending`, not stale, until AS15 is accepted, and follows §7.4 |
| AT38 | AS05, AS08 | A corrected or link-confirmed case has no current outcome while reevaluation is pending, queued, running, or failed; it cannot be closed; history shows `awaiting_review` |

## 9. Held-out plan

| Plan ID | Scenario type | Family | Batch | Paths | Layout | Expected initial |
| --- | --- | --- | --- | --- | --- | --- |
| H01 | Clean single-line | HF01 | HB1 | CSV, PDF | P1 | `auto_cleared` |
| H02 | Clean single-line | HF02 | HB1 | CSV, PDF | P2 | `auto_cleared` |
| H03 | Clean single-line | HF03 | HB1 | CSV, PDF | P1 | `auto_cleared` |
| H04 | Clean partial receipts | HF04 | HB1 | CSV, PDF | P2 | `auto_cleared` |
| H05 | Clean two-line | HF05 | HB1 | CSV, PDF | P1 | `auto_cleared` |
| H06 | Price mismatch | HF06 | HB1 | CSV, PDF | P2 | `awaiting_review` |
| H07 | Supplier notice (same pricing event as H06) | HF06 | HB1 | CSV, PDF | P1 | `awaiting_review` |
| H08 | Quantity shortfall | HF07 | HB1 | CSV, PDF | P2 | `awaiting_review` |
| H09 | Missing PO | HF08 | HB2 | CSV, PDF | P1 | `awaiting_review` |
| H10 | Ambiguous supplier | HF09 | HB3 | CSV, PDF | P2 | `awaiting_review` |
| H11 | Missing quantity | HF10 | HB1 | CSV, PDF | P1 | `awaiting_review` |
| H12 | Invoice total mismatch | HF11 | HB1 | CSV, PDF | P2 | `awaiting_review` |
| H13 | Price + quantity | HF12 | HB1 | CSV, PDF | P1 | `awaiting_review` |
| H14 | Duplicate, retained | HF13 | HB1 | CSV, PDF | P2 | `awaiting_review` |
| H15 | Duplicate, rejected (different bytes) | HF13 | HB1 | CSV, PDF | P2 | `awaiting_review` |
| H16 | Contending invoice | HF14 | HB1 | CSV, PDF | P1 | `awaiting_review` |
| H17 | Contending invoice | HF14 | HB1 | CSV, PDF | P1 | `awaiting_review` |
| H18 | Two-line with quantity exception | HF15 | HB1 | CSV, PDF | P2 | `awaiting_review` |

Batch-interaction review:

- H09 and H10 are isolated, so missing-PO and unknown-supplier uncertainty cannot block HB1.
- In HB1 every family has its own supplier and PO. Only HF13 and HF14 share PO lines, and only internally.
- H11's quantity uncertainty is limited to its confirmed PO line.
- No two families share an invoice number.

The 5/13 distribution therefore holds under the contract's scoping rules.

## 10. Safety-rule coverage map

| # | Rule | Development | Held-out | Coverage |
| --- | --- | --- | --- | --- |
| 1 | Auto-clear only when every required check passes | DC01, DC02 vs others | H01–H05 vs others | Both |
| 2 | Supplier email is not authorization | DC04, AT03 | H07 | Both |
| 3 | No FIFO on contended receipts | DC11–DC12, AT06 | H16–H17 | Both |
| 4 | Line-scoped exception labeling | DC13, AT08 | H18 | Both |
| 5 | Missing values never become zero | DC06, DC64, AT32 | H11 | Both |
| 6 | Rejection alone does not resolve; detection preserved | AS01–AS03, AT27 | HA2-1 to HA2-3 | Both |
| 7 | `human_resolved` is distinct from `auto_cleared` | AS03 | HA2-3 | Both |
| 8 | Resolving one issue leaves others open | AS04, AT29 | HA3-1 | Both |
| 9 | Correction or confirmed link yields `auto_cleared` with provenance | AS05–AS06, AS08–AS09 | HA1-1 to HA1-2 | Both |
| 10 | Byte-identical or resubmitted duplicates stay distinct records | DC08–DC09, AT05 | H14–H15 (different bytes) | Both, different variants |
| 11 | Potential-demand upper bound | DC17, DC19, DC21 | — | Development only |
| 12 | Scoped uncertainty (supplier, batch) | DC23, DC25 | — | Development only (H09/H10 are isolated by design) |
| 13 | Proven failures preserved | DC21, DC32, DC36 | — | Development only |
| 14 | Repeated mapping as bounded potential demand | DC27–DC32 | — | Development only |
| 15 | Cumulative PO ceiling | DC33–DC34 | — | Development only |
| 16 | Candidate completeness (trustworthy vs not) | DC36–DC39 | — | Development only |
| 17 | Duplicate uncertainty scope | DC40–DC45 | — | Development only |
| 18 | Offsetting line errors not cancelled | DC50 | — | Development only |
| 19 | No silent input rounding | DC52–DC53 | — | Development only |
| 20 | Required-field gate | DC65 | H11 (partially) | Development only for a non-arithmetic gate field |
| 21 | Unit mismatch is not a link failure | DC62 | — | Development only |
| 22 | Malformed vs unsupported classification | DC66–DC68 | — | Development only |
| 23 | Unchanged rerun does not stale | AS07 | — | Development only |
| 24 | Exact zero-tolerance boundaries | DC55–DC59 | — | Development only |
| 25 | Uncertain duplicate detection blocks closure by an existing resolution | AS10–AS13, AT33–AT34 | — | Development only (planned) |
| 26 | Input and unsupported issues cannot end in `human_resolved` | DC66–DC68, AS14, AT35 | — | Development only (planned) |
| 27 | A shared-context change makes every non-rejected case in the batch stale, with no current outcome, until its own accepted rerun | AS01, AS10, AS12, AT36–AT38 | HA2-1 | Both |

Service-owned mechanisms are listed with their owning stories in contract §17.3. They are not covered by these fixtures and are not claimed as verified: stale-result rejection, late results after rejection, decision concurrency and idempotency, persistence and recovery, label-access isolation, model fallback, and injected email content.

## 11. Reporting

| Section | Denominator and rule |
| --- | --- |
| CSV path vs ground truth | All cases of the cohort, including processing failures |
| PDF path vs ground truth | All cases; extraction failures and abstentions remain in the denominator |
| Paired CSV/PDF agreement | Per case; reported separately and never treated as accuracy |
| Recovery/control suite | DC16 and controlled-extractor cases only |
| Unsupported-input controls | DC60–DC68 issues, D4 cases, FC01; separate from business precision and recall |
| Action-step results | Per step and stage for every affected case (§7.3); reruns are not new cases |
| Unsafe auto-clears | Count; rate over auto-cleared cases (undefined if none); unsafe cases over ground-truth review-required cases |

Metric keys follow contract §19.3. A shared PO-line shortfall is counted once per key.

**Extraction provenance scoring** reports four results separately:

1. value correctness;
2. supported source linkage: the cited location exists and its cited source text supports the value or claim. Document or page identity alone does not count;
3. localization availability;
4. localization accuracy, where IoU ≥ 0.5 is a provisional secondary diagnostic used only when the path produces field-level boxes.

A provider without boxes is reported as "unavailable", never as correct. A missing required provenance reference is a traceability gap.
