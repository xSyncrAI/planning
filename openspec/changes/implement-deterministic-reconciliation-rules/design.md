# Design: deterministic reconciliation rules (xSyncrAI-048)

Revision 4, November 16, 2026.

- Revision 2 answered the [independent planning review][review]; D16 maps its findings.
- Revision 3 addresses only F2, F3 and F4, the findings the [re-review addendum][rereview] left open; D18 records each one.
- Revision 4 addresses only F2 and F4, the findings the [closure addendum][closure] left open; D19 records each one.
- Planning review: the [revision-4 closure addendum][closure4] recorded **PASS within the stated owner-decision and interface prerequisites**. All owner decisions and interface approvals remain pending. The [provenance record][provenance] lists the reviewed identities and the post-review status and link edits.

This is a planning revision only: no policy is adopted and no runtime acceptance is claimed.

## Context

See [proposal.md](proposal.md) for motivation and for the dependency on the unmerged preparation. In this document, "prep §N" means a section of the [preparation note][prep] pinned at `9691896`, and "§N" means the [fixture contract v0.1][contract].

**What the 043/044 sources provide (read from `origin/main` `4d2f2b2`):**

- **043.** [043][d043] is a *logical* contract. Its `checks` section consists of `CheckObservation` plus check type, scope, participants, compared decimal values, tolerance, applicability basis, source and derived references, and rule version. Shared checks are identified by context, PO line and check type. Derived values carry the snapshot, rule version and inputs, and must form an acyclic graph.
- **044 sample scope.** [044][c044] is a credential-free sample covering one invoice row and one line. `Observation.check_type` admits only `line_arithmetic` and a stubbed `po_compatibility`. Scope is limited to `case_id` and `line_id`. `compared_values` is an unnamed tuple, `failure_code` is always null, and `Derived.operation` admits only `quantity_times_unit_price`. The rule version is fixed at `sample-v1`, `receipt_quantity` is never reconciled, and `Link.confirmed` is fixed at false.
- **044 divergence from the labels.** The sample files an unavailable `line_arithmetic` under category `input`. The generated labels give that check a null code and no category.
- **Consequence.** The sample does not implement production matching, receipt coverage, PO-line scope, duplicate registry evaluation, codes, metrics or the catalogue. 048 does not extend or reinterpret it. 048 reuses the foundation `CheckObservation` projection and the reference semantics of 044's source and derived references wherever they are compatible.

**Contract drift since the preparation.** Between `61f1216` and `4d2f2b2`, only §8.4 and the §17.2 O1/O3 rows changed. Every clause cited here is unchanged.

## Goals / Non-Goals

**Goals:**

- Define interfaces, identities, arithmetic, path coverage, verification boundaries and the tracking route precisely enough that apply work can start once 047 is delivered.
- Leave open only the named owner decisions and the proposed 047 agreement.

**Non-Goals:**

- Matching (047).
- Extraction, and extraction quality on any PDF path (046).
- Explanations (049).
- Outcomes, freshness and import (039/050).
- Replays.
- Held-out evaluation (064).
- Wiring the rules into the production graph (050).
- Any edit to the contract, manifests, D16, catalogues, goldens, labels, sealed artifacts, the preparation branch or the review report.

**In scope even though it is not a CSV concern:** rule evaluation over *normalized* inputs that originated in a PDF. This includes PDF-origin citations, unverified extracted item codes and injected extractor values (D11).

## Decisions

### D1. Ownership boundaries

| Layer | Owner | Boundary rule |
| --- | --- | --- |
| Normalized and validated fields; raw text; source references; correction origin; item-verification status | 024, 046 | 048 never re-parses source text and never infers an absent value |
| Extraction from real-provider PDFs: accuracy and provenance scoring on the development paths | 046 | 048 makes no claim that this ran |
| Controlled-extractor outputs | 018 (delivered as declared test inputs) | Used in the controlled suite only. Never counted as provider evidence |
| Resolving supplier, PO, PO-line and receipt references to records; confirming links; candidate sets | **047** (proposed agreement D4) | 048 never creates, narrows or confirms a link, and an adapter never invents missing information |
| Predicates over frozen records (§7.1–§7.3, §10–§13); receipt eligibility; trustworthy limits; registry scopes | **048** | Deterministic, versioned, one frozen context, no allocation |
| Prose, uncertainty wording, display strings | **049** | Consumes 048's typed payloads and prerequisite lists |
| Review blockers and the advisory eligibility flag | 050 | Applies the gate as the owner decides it (D13) |
| Outcomes, freshness, rejection precedence, import and deduplication of shared results | 039, 050 | 048 never emits an outcome |
| End-to-end runs on real-provider PDFs through the graph (extraction, matching, rules) | 050 integration, using 046 adapters | Uses the 048 comparator and the gated-key list (D11). 048 does not execute it |
| Held-out measurement | 064 | Sealed compatibility is not verified here |
| Replays Q1–Q9 | Unowned ([prep §7][prep-7]) | 048 runs only snapshot and changed-snapshot tests |

### D2. Placement

The engine is a pure package, `agentic-workflow/src/rules/`, with closed models in `src/contracts/rules.py`. It does not import LangGraph, provider code, `synthetic/`, `tasks/` or evaluation paths. An adapter maps its output into 043's *logical* `checks` and lineage sections; it does not pretend the output fits 044's one-line `BusinessResult`. The runner, budgets, sample logic and preparation evaluator are not copied.

### D3. Identities: shared results versus request envelopes

- **Shared identity.** Each shared PO-line result has one canonical `shared_subject` = uuid5(snapshot ID, batch-context version, PO-line ID, check type, rule version). The request and the case do not enter it.
- **Per-case observations.** A case's observation of a shared check is an envelope. It carries a per-request `check_id` (the 044 pattern), the `shared_subject`, and that case's participant record.
- **Import.** 039 and 050 store one physical shared result per `shared_subject`. Separate case requests in the same context reference that result; they never multiply it (§19.3).
- **Invoice, line and field observations** are keyed by (case, input revision, scope, check type). Their `check_id` is a per-request envelope.

### D4. Proposed 047 dependency agreement (not delivered behavior)

047 has no plan or delivery. This section is a **proposed dependency agreement** for 047 and 048 to confirm or amend. If 047 delivers different *semantics*, this plan, including the spec, is amended through review. An adapter may change shape, but it never fabricates information that is missing.

| Input | Proposed content | Why rules need it |
| --- | --- | --- |
| Supplier link | `confirmed` (basis `exact` or `reviewer`, supplier record, evidence references) or `unresolved` | `supplier_identity`; applicability basis |
| PO reference resolution | `absent`, `unmatched` (value present, no PO in the snapshot), or `resolved` (PO record and the PO's supplier record), plus link confirmation state | `po_link`: `missing_po` against `po_supplier_mismatch` (operands are the invoice and PO suppliers); the S7a branch |
| Per-line PO-line state | One of: (a) `confirmed`, with basis and evidence. (b) `candidates`, with members, a `trust` value (`trustworthy`, `trustworthy_empty` or `untrustworthy`) and a `trust_basis`. The basis lists the closed-world assumptions relied on (C1 snapshot completeness, C2 canonical items, by the identifiers the rule version declares), the verified fields that narrowed the set under C3 with their link or field references, and, when untrustworthy, the failed condition. (c) `repeated_mapping`, with the mapped PO-line record, every member line key of this invoice mapped to it, the cited `po_line_number` source references, the PO link state it depends on, and the underlying per-line link or candidate records, retained unchanged | §12.3–§12.6 demand classes. Distinguishes an established empty set (DC36) from an absent or untrustworthy one (DC38/DC39). Places a repeated mapping's single potential demand on its supplied PO line (§12.3). Makes C1 and C2 inspectable |
| Item verification | `structured_csv`, `confirmed_by_link` or `extracted_unverified` | §12.5 C3: an unverified extracted item never narrows a set (DC38 → DC39) |
| Receipt-line resolution | The PO line it references by exact keys, or none | Input to the §12.1 and §7.3 predicates, which 048 evaluates |
| Validated numeric fields (from 046; revision 4) | Validated plain-decimal text, canonical or not (redundant trailing zeros allowed), with its known or unknown classification, its §5.4 findings, its raw text and its source reference | The D7.2 domain conversion consumes the validated text. Citations keep the raw text |
| Never supplied | AI-only narrowing as confirmation; labels; plan IDs; expected sets | §19.4 |

### D5. Per-check input/output matrix

All checks emit `execution_state`, `result` (null unless completed), `code`, `category`, `unavailable_prerequisites`, `applicability` (references to the link, candidate-set, field and correction records used), named operands and citations. An unknown operand is an explicit null.

| Check (scope) | Required inputs | Operands and payload | Codes and categories | Unknown or blocked handling | Citations |
| --- | --- | --- | --- | --- | --- |
| `record_structure` (invoice) | S fields, repeated headers, line numbers | Conflicting field or line number, with every conflicting row and cell | `record_structure_conflict`, `repeated_line_number` (input) | — | Conflicting cells |
| `input_validation` (field) | Raw text and classification from 046 | Field path (scope, line key, name), raw text, class | §5.4/§5.3 codes. Multiple codes allowed per field | — | The cell |
| `required_fields` (invoice, line) | Known-value items | Unknown items | `missing_required_field`, or null under D8 precedence | Gated under R1/S7b | — |
| `currency_supported` (invoice) | `currency` | `currency` | `unsupported_currency` (unsupported) | Unable if unknown | The cell |
| `supplier_identity` (invoice) | Supplier link (D4) | Supplier record and basis | `supplier_unresolved` (reason) | Unable | Supplier cell; reviewer evidence |
| `po_link` (invoice) | Confirmed supplier; PO resolution | Invoice supplier, PO supplier | `po_supplier_mismatch` (business); `missing_po` (reason) | Unable; S7a-gated if `unmatched` | PO cell; PO record |
| `duplicate_detection` (invoice) | Confirmed supplier, `invoice_number`, the full registry including rejected records | Per candidate: case and record ID, supplier, raw number, stated total, PO references, rejection state | `possible_duplicate` (business) | Unable within the §13 scope | Both number cells |
| `invoice_total_arithmetic` (invoice) | Stated line amounts, tax, shipping, discount, total | `line_amounts[]`, `tax`, `shipping`, `discount`, `expected_total`, `stated_total` | `invoice_total_mismatch` (business) | Unable if any input is unknown | Stated amounts |
| `line_arithmetic` (line) | `quantity`, `unit_price`, `line_amount` | `quantity`, `unit_price`, `expected_line_amount`, `stated_line_amount` | `line_arithmetic_mismatch` (business) | Unable, null code | Stated amount |
| `po_line_link` (line) | `po_link` pass; PO-line state; item agreement | PO-line record; invoice item and PO-line item | `po_line_item_mismatch` (business) | Unable, null code | Item cells |
| `unit_compatibility` (line) | Invoice unit, PO-line unit | `invoice_unit`, `po_unit` | `unsupported_unit_conversion` (unsupported) | Unable if either is unknown | Unit cells |
| `unit_price_vs_po` (line) | Linked PO line; compatible unit; both currencies USD | `invoice_unit_price`, `po_unit_price` | `price_mismatch` (business) | Unable, for example for a EUR PO | Both price cells |
| `receipt_coverage` (PO line) | Participants (D4 states), eligible receipts, trustworthy limit | `confirmed_demand`, `potential_demand`, `limit` (null if untrustworthy), contributing receipts, participants | `receipt_coverage_shortfall` (business) | §12.4 order | Participant quantities; receipt quantities |
| `po_quantity_ceiling` (PO line) | Participants, `ordered_quantity` | As coverage, with the ordered quantity as `limit` | `po_quantity_exceeded` (business) | §12.4 order | Participant quantities; ordered quantity |
| Field finding | 046 classification | As `input_validation` | Input or unsupported | — | The cell |
| Batch reference finding: key or relationship | Frozen reference rows | Record kind, reference key, conflicting columns, **every** conflicting row with cited cells, affected PO lines and cases, blocked checks (D16 item 6) | `reference_key_conflict`, `reference_relationship_conflict` | Blocks the listed checks | All conflicting cells |
| Batch reference finding: field | Classification of a reference-record field (for example, PO `currency`) | Record kind, reference key, field, raw text, class, affected PO lines and cases, blocked checks and metrics | §5.3/§5.4 codes, for example `unsupported_currency` (unsupported) | Blocks dependent comparisons (§10.2 currency comparability) | The cell |

### D6. Issue subjects and demonstrations

M6 makes an issue unique by (case, check type, `subject_key`). Subject keys are therefore case- and check-scoped, and they include the code so that one scope can hold several issues. Batch reference findings are not case issues. They are identified per snapshot.

```text
subject_key   := scope "|" code [ "|" qualifier ]
scope         := "invoice"
               | "line:" L
               | "po_line:" PO ":" PL
               | "field:invoice:" F
               | "field:line:" L ":" F
L             := invoice line_number text (the logical key; never a row ordinal)
PO, PL        := po_number and po_line_number of the PO-line reference record (§6.3 logical key)
F             := closed field name
qualifier     := the conflicting header field name for record_structure_conflict
               | the repeated line_number for repeated_line_number

batch_finding := (snapshot, "ref:" kind ":" refkey [ ":" F ] "|" code)
kind          := "supplier" | "po" | "po_line" | "receipt_line"
refkey        := supplier_id | po_number | po_number ":" po_line_number
               | receipt_id ":" receipt_line_id
```

**Why the keys cannot collide.** Every component is one of:

- an `id` in the `[A-Za-z0-9_./-]` charset, which contains neither `:` nor `|`;
- an `int+`;
- a closed name.

Each production also has a fixed number of components. Opaque `key` values, such as `source_invoice_record_id`, never appear in subjects.

**Repeated line keys.** A line key that repeats stays one logical key. Its checks have one observation per key, and that observation cites every row. Row ordinals appear only in citations; they never make an ambiguous line distinct or valid. Each distinct repeated number gets its own `repeated_line_number` finding.

**PO-line issues.** Each participating case gets one issue per PO line and code, for example `po_line:PO-7:1|receipt_coverage_shortfall`. Its scope content includes the canonical `shared_subject` (D3) and that case's participant lines. The shared result stays single; the issues are its per-case review handles.

**Reference fields.** A field finding on a reference record uses the `ref:…:<F>` form. Aggregate key or relationship conflicts omit `F`, because their payload lists every conflicting column and row.

Scope content is the inspectable payload from D5, plus its canonical digest. The digest detects changes but never replaces the payload.

| Demonstration | Identity and payload outcome | Source |
| --- | --- | --- |
| Two lines with the same field error (`1,000` as quantity on lines 1 and 2) | `field:line:1:quantity\|malformed_value` and `field:line:2:quantity\|malformed_value` are distinct | Constructed (V2) |
| Two different invoice-scope issues: DC70's total mismatch plus line and PO-line issues; a header conflict plus a repeated line in one record | `invoice\|invoice_total_mismatch` on `invoice_total_arithmetic`. `invoice\|record_structure_conflict\|invoice_date` and `invoice\|repeated_line_number` on `record_structure` are distinct | DC70; constructed |
| Conflicting receipt | Batch finding `ref:receipt_line:<key>\|reference_key_conflict` with both rows and both cited cells; limit null | DC35 |
| Unsupported PO currency | Batch finding `ref:po:PO-9:currency\|unsupported_currency` (unsupported), listing the affected PO lines, cases and blocked checks. `unit_price_vs_po` is unable; no price metric is emitted | Constructed (no fixture) |
| One case with two PO-line shortfalls (lines 1 and 2 on `PO-7` lines 1 and 2, each short) | Two shared results with distinct `shared_subject`s, and two case issues: `po_line:PO-7:1\|receipt_coverage_shortfall` and `po_line:PO-7:2\|receipt_coverage_shortfall` | Constructed |
| Two repeated line numbers (rows numbered 1, 1, 2, 2) | `invoice\|repeated_line_number\|1` and `invoice\|repeated_line_number\|2`. Lines `line:1` and `line:2` each have one observation per check, citing both of their rows | Constructed |
| A repeated mapping contributing potential demand (contract D4-a: lines of 20 and 20 both mapping to PO-1045/L1; a confirmed 15; 60 received) | The supplied `repeated_mapping` names PO-1045/L1 and both member lines. Demand: confirmed 15, potential 40 on that PO line only, so 55 ≤ 60 and the result is `pass`. The member lines' own coverage is `unable_to_evaluate`, and `unsupported_repeated_po_line_mapping` is raised | §12.7 D4-a; DC27 |
| Supplier-mismatched PO | `po_link` fails `po_supplier_mismatch` with invoice and PO supplier operands | Constructed (no fixture) |
| Trustworthy empty candidate set | `po_line_link` unable; candidate trust `trustworthy_empty`; blocks no PO line | DC36 |
| Duplicate with a different amount and PO | `invoice\|possible_duplicate` with candidate operands (total 5500.00 vs 6750.00; `P79/1` vs `P80/1`) | DC79/DC80 |

### D7. Exact arithmetic and failure handling

This makes [prep §8][prep-8] a *proposed* 048 requirement. It is part of decision T2 (D13) and is not adopted. Revision 3 completes the invariant; see D18 F2.

1. **Representation.** Every number is a pair `(c, s)` of Python integers meaning `c × 10^-s`: `c` is signed and `s ≥ 0`. It is built only from validated plain decimal text by string splitting:
   - `sign` is an optional leading `-`;
   - `s` is the number of fraction digits;
   - `c = int(sign + integer_digits + fraction_digits)`.

   No `decimal` module, float or context is used anywhere in `src/rules`. The engine has **one arithmetic route**: integers. Inputs are validated text from 046, and outputs are text.
2. **Rescaling.** Rescaling up by `k` gives `(c × 10^k, s + k)`; it is always exact. Rescaling down by `k` requires `abs(c) % 10^k == 0` and gives `(c // 10^k, s − k)`, with the sign kept. A nonzero remainder is an unexpected loss of exactness (D7.6). **Domain conversion (the input boundary; revision 4).** Every validated input enters arithmetic through `to_domain(text, S)`, with `S` = 3 for quantity, 4 for price and 2 for money.
   - The text is parsed as in D7.1 to `(c, s)`.
   - If `s ≤ S`, the value is rescaled **up** by `S − s`.
   - If `s > S`, it is rescaled **down** by `s − S`. This succeeds exactly when the discarded digits are all zero, which is a redundant representation that §5.2 accepts by value, such as `40.0000`.
   - A nonzero discarded digit means the value has meaningful precision beyond its scale. §5.4 classifies that as `excess_precision`, and 046 reports it as an unknown value, so it never reaches rules. If it does reach `to_domain`, the precondition is violated and the derivation fails (D7.6). The value is never rounded.

   The boundary therefore accepts every valid representation, canonical or not. No canonicalization by 046 is assumed. Raw text stays separate, for citations.

   **Normalization** means only this exact rescaling to the domain scale. Stripping trailing zeros happens only in wire output (D7.4).

   After conversion, quantity is always at scale 3 and price at scale 4, so every quantity × price product is at **scale 7**. This holds however many digits the source text had.
3. **Operations.**
   - **Sum and difference:** align both operands to `max(s1, s2)` by rescaling up, then add or subtract `c`.
   - **Product:** `(c1 × c2, s1 + s2)`. Quantity × price therefore has scale 7 *because* its inputs are aligned to 3 and 4.
   - **Comparison:** align, then compare the integers.
   - Signs are preserved throughout. A negative expected total (discount greater than the other amounts) and a negative price variance (invoice price below the PO price) are ordinary exact values. Neither is an invalid input or an absolute value.
4. **Wire output.** Wire text is `"-"` if `c < 0`, followed by `abs(c)` zero-padded to at least `s + 1` digits, with the point inserted `s` digits from the right. Trailing fractional zeros and a bare point are removed, and `-0` becomes `0`. This is the 008 `canonical_decimal` form accepted by `DerivedDecimal`. Values are compared by value.
5. **The one permitted rounding.** `round_half_up_line_amount(p)` accepts only a **nonnegative** product at scale 7, and returns `(q + (2*r >= 10^5), 2)` where `q, r = divmod(p.c, 10^5)`. Any other input, whether negative or at another scale, is a precondition violation and is handled as D7.6. Valid domains make the product positive (§5.3), so this never fires on valid input. `0.12500 → 0.13` is ordinary behavior. Signed totals, variances and metrics are never rounded; display rounding belongs to 049 and 058.
6. **Failed derivations.** Each derived value names its operation and inputs (D3). An unexpected loss of exactness, or a violated precondition, fails that derivation. A failed derivation:
   - emits no value;
   - adds a `derivation_failures` diagnostic: planned derived ID, operation, inputs and the proposed code `exact_arithmetic_failed`;
   - propagates to every derivation that consumes it.
7. **Effect on checks.** D5 fixes each check's **result-determining operands**:
   - **Price check:** the two prices.
   - **`line_arithmetic`:** the expected and stated amounts.
   - **`invoice_total_arithmetic`:** the expected and stated totals.
   - **Coverage and ceiling:** confirmed demand, potential demand and the limit.

   If a result-determining operand is a failed derivation, the check has `execution_state="processing_failed"`, `result=null`, `failure_code="exact_arithmetic_failed"` and `issue_category=null`, because a processing failure is not an issue (§17.6). The check never has `result="processing_failed"`, and no subset reasoning is applied. Every case-level participant result of a failed shared check is likewise `processing_failed` with a null result.
8. **Effect on metrics (revision 4).** Metrics are values, not checks: they have no execution state or result.
   - Each metric is decided **separately**, from its own derivations and its own eligibility (D9).
   - A metric is emitted only when it is eligible **and** its own derivations succeeded.
   - A failed derivation suppresses only the metrics whose own formulas consume it.
   - An omitted metric never changes any check result. It never suppresses another metric whose formula does not consume the failed derivation, and it is never replaced by zero.
   - `invoice_value` is a companion metric. It is eligible only while at least one other line metric is **actually emitted** on that line (D9).

   A metric that is not emitted has exactly one of three meanings. Consumers must never read any of them as zero:

   | Meaning | When | What is recorded |
   | --- | --- | --- |
   | **Not eligible** | The emission condition is false: the governing check passed, or `invoice_value` has no emitted companion | Nothing. The check result, or the companion's own state, explains it |
   | **Unavailable** | The governing check is `unable_to_evaluate` or `processing_failed` | No metric diagnostic. The check carries its reason or processing diagnostic |
   | **Computation failed** | The metric is eligible, but one of its own derivations failed | A `metric_omissions` entry: metric, scope, failed derivation ID, and the proposed code `exact_arithmetic_failed` (T2) |
9. **Missing or invalid source values** are not derivation failures. They stay ordinary prerequisite states (`unable_to_evaluate`) or 046 input findings.

**Paper examples:**

| Case | Computation | Result |
| --- | --- | --- |
| `1.2 + 0.003` | `(12,1)` → `(1200,3)`; `+ (3,3)` = `(1203,3)` | `1.203` |
| Negative variance: invoice price `95.0000`, PO `100.0000`, quantity `2` | `(950000,4) − (1000000,4)` = `(−50000,4)`; `× (2000,3)` = `(−100000000,7)` | `-10`. The price check fails on `95` vs `100`; variance `-10` is exact and unrounded |
| Negative derived total: one line `10.00`, tax, shipping `0.00`, discount `25.00` | `(1000,2) + 0 + 0 − (2500,2)` = `(−1500,2)` | Expected total `-15`. It is compared with the stated total, and `invoice_total_arithmetic` fails if they differ; nothing is reclassified as invalid |
| Failed variance, no other metric (revision 4) | Price check `95` vs `100` completes as `fail`; receipts are sufficient; the injected variance derivation fails | The check stays `fail` with both operands. `price_variance` is **computation failed** and recorded. `invoice_value` is **not eligible**, because no other line metric is emitted; nothing is recorded for it |
| Failed variance beside a surviving quantity metric (the reviewer's example, revision 4) | One confirmed line: quantity `60`, invoice price `105`, PO price `100`, trustworthy receipt limit `50`, one participant. The injected failure is in the variance derivation only | `unit_price_vs_po` `fail` (105 vs 100) and `receipt_coverage` `fail` (60 vs 50), both unchanged. `price_variance` is computation failed and recorded. `unsupported_quantity_value` = (60 − 50) × 105 = **1050**, emitted. `invoice_value` = 60 × 105 = **6300**, emitted as 1050's companion. `po_line_shortfall` = **10**, emitted. Nothing is summed |
| Failed companion only (revision 4) | Same line; only the `invoice_value` derivation fails | `price_variance` 300, `unsupported_quantity_value` 1050 and `po_line_shortfall` 10 are emitted. `invoice_value` is computation failed and recorded. Both checks stay `fail` |
| Failed required operand | The `expected_line_amount` derivation fails | `line_arithmetic` is `processing_failed` with a null result and no compared expected value. Unrelated checks complete |

### D8. Result and reason-code precedence (proposed; applies only as decided)

**Definition.** A `fail` is **proven** only when every result-determining operand (D7.7) is known, trustworthy, exactly derived and attributable to the observation's own scope. Uncertainty in *other* operands or scopes does not prevent proof (§10.1; §12.4 step 1). A failed derivation, or an operand from an ambiguous repeated line key, is never proof.

For one scoped check, apply the first rule that matches:

1. A result-determining operand is a failed derivation → `processing_failed`, result null (D7.7).
2. The check is keyed to a repeated logical line key, or a result-determining operand comes from such a key → `unable_to_evaluate`.
   - Unavailability follows from §7.1, because no row value is chosen, and §10.2, because a prerequisite is unknown. D16 item 5 labels it, and it is current behavior.
   - The code is null **[S7b, only if adopted]**; otherwise the key is gated.
   - This applies **at that key only**. Checks whose result-determining operands do not depend on that key keep their own results, including proven failures on other lines.
3. A proven `fail` (definition above) → `fail`.
4. **[R1 S4]** An unknown known-value item (§5.4) makes `required_fields` `unable_to_evaluate` (`missing_required_field`). DC60 is an example: conflicting `invoice_date` headers make the date unknown.
5. **[R1 S2, only if adopted]** A link reference's presence or absence never raises `missing_required_field`. Link checks use `supplier_unresolved`, `missing_po` or null.
6. **[S7a, only if adopted]** A present, valid, unmatched `po_number` gives `po_link` `unable_to_evaluate` (`missing_po`). The value stays present.
7. Another missing prerequisite → `unable_to_evaluate`, with the §10.2-named reason or null.
8. Otherwise → `pass`.

While a bracketed rule is undecided, every key it affects is **gated** (D11). Rule 4 applies today for known-value items; its interaction with link items is the R1 question. These rules add no generic suppression: they order the existing outcomes and the decisions already listed.

**Precedence examples:**

| Example | Rule applied | Outcome |
| --- | --- | --- |
| Proven price mismatch; variance derivation fails | 3; metrics follow D7.8 | `unit_price_vs_po` `fail`; variance omitted with a diagnostic |
| `expected_line_amount` derivation fails | 1 | `line_arithmetic` `processing_failed`, result null |
| Rows numbered 1, 1, with `10 × 20.0000 = 210.00` and `5 × 10.0000 = 50.00`; line 2 has a unique key and a price mismatch | 2 for line 1 and the invoice total (which needs every stated line amount); 3 for line 2 | Line-1 checks and the invoice total are unable (null code if S7b is adopted; gated otherwise), so no line-1 arithmetic failure is asserted. Line 2's `price_mismatch` stays `fail` |
| DC60: conflicting date header, unique line keys | 4 | `record_structure` `fail`; invoice `required_fields` `missing_required_field`; line `required_fields` `pass`; S7b does not apply |

### D9. Metrics (D16 item 7, proposed as T1)

| Metric | Formula, exact | Emitted only when |
| --- | --- | --- |
| `price_variance` (line) | (invoice price − PO price) × quantity | `unit_price_vs_po` completed `fail`. Both currencies known and USD, and all operands known |
| `unsupported_quantity_value` (line) | (confirmed demand − limit) × invoice unit price | `receipt_coverage` completed `fail` on the PO line, with **exactly one** participant, which is confirmed |
| `po_line_shortfall` (PO line) | confirmed demand − limit | `receipt_coverage` completed `fail` and all participating demand is confirmed. One figure per PO line |
| `invoice_value` (line) | quantity × invoice unit price, unrounded | Its own derivation succeeded **and** `price_variance` or `unsupported_quantity_value` is actually emitted on that line. It depends on no other metric's formula (revision 4) |
| Ceiling excess | — | Never emitted |

**Each metric's own derivations** (revision 4):

| Metric | Own derivations |
| --- | --- |
| `price_variance` | invoice price − PO price; then × quantity |
| `unsupported_quantity_value` | the PO line's shortfall (confirmed demand − limit); then × invoice unit price |
| `po_line_shortfall` | the same shortfall derivation |
| `invoice_value` | quantity × invoice unit price |

A failed shortfall derivation therefore suppresses both `unsupported_quantity_value` and `po_line_shortfall`, and nothing else. Metrics are never summed and never decide results. A metric that is not emitted is not eligible, unavailable or computation failed (D7.8); there is no metric result or execution state.

### D10. Codes and rule versions

- **Closed catalogue.** It contains the §10.2 failure and reason codes, the §5.3/§5.4 input and unsupported codes, the §7 structure and reference codes, and `unsupported_repeated_po_line_mapping`. None of these is new.
- **Proposed processing diagnostic (new; T2).** `exact_arithmetic_failed` is **not** current fixture vocabulary. It is a processing-design addition, proposed under T2:
  - **Catalogue:** it sits in a separate processing-code section of the catalogue.
  - **Placement:** `failure_code` on a check with `execution_state="processing_failed"`, `result=null` and `issue_category=null`; also the `code` of `derivation_failures` and `metric_omissions` entries.
  - **Propagation:** D7.6–D7.8.
  - **Boundaries:** it is not a business exception, an issue, or a contract amendment. Until T2 is decided it is a proposal, and the rule version stays provisional.
- **`unavailable_prerequisites`** uses a closed vocabulary: `supplier_identity`, `po_link`, `po_line_link`, `field:<name>`, `limit_untrustworthy`, `unbounded_participant`, `potential_demand_exceeds_limit` and `record_structure`.
- **Rule version** `p2p-rules-v0.1.N`. The version table records the contract version, the decisions (R1, S7a, S7b, T1–T3) and the catalogue digest. A version with any gating decision unrecorded is `provisional` and cannot be accepted.

### D11. Path coverage and gated expectations

| Suite | Inputs | Expectations | Status in 048 |
| --- | --- | --- | --- |
| **CSV rule conformance** | Generated `runtime/` CSV → 024/046 deterministic validation → 047 → 048 | Generated CSV labels, v0.1 and v0.2 initial compositions | Run (V3a) |
| **Controlled-PDF rule conformance** (recovery/control suite) | DB4 (DC16) and DB16 (DC38, DC39), complete batch contexts. The declared controlled outputs → 046 deterministic validation (no provider) → 047 → 048 | Rendered controlled labels (017 inventory, delivered by 018) | Run (V3b). Never counted as provider evidence |
| **PDF-origin provenance and candidate units** | Constructed normalized inputs with PDF references, unverified items and injected-value fields | Contract tables; renderer "three truths" | Run (V2/V3c) |
| **Real-provider rule and integration paths** | 15 v0.1 and 10 v0.2 real-provider invoice runs | PDF labels, which equal the CSV labels except provenance (renderer spec) | **Not run by 048.** Handoffs: extraction quality → 046; end-to-end rules on provider output → 050; held-out → 064. 048 supplies the comparator and gated list |

**Gated expectations** are full scoped check keys, not cases and not trials. They are counted separately by path and never summed into a suite denominator:

| Decision | CSV | Controlled PDF | Real-provider PDF (handoff) |
| --- | --- | --- | --- |
| R1 (`required_fields`) | 29: v0.1 DC14 inv/L1, DC15 inv/L1, DC18 inv/L1, DC20 inv/L1, DC22 inv/L1, DC24 inv, DC26 inv/L1, DC27 L1/L2, DC29 L1/L2, DC31 L1/L2, DC36 inv/L1, DC43 inv/L1; v0.2 DC85 inv/L1, DC86 inv/L1, DC87 inv/L1 | 4: DC16 inv/L1, DC38 inv/L1 | 4: DC14 inv/L1, DC15 inv/L1 |
| S7a (invoice `po_link`) | 3: DC18, DC20, DC22 | 1: DC16 | 0 |
| S7b (L1 `required_fields` code) | 1: DC61 | 0 | 0 |
| **Distinct keys** | **33** | **5** | **4** |

- The cross-path decision union is 42 (from the [pinned inventory][valrep]). The R1 and S7a sets overlap in *cases* (DC18, DC20, DC22, DC16) but not in keys.
- DC24 L1 is an ungated control: it is unknown under every reading. DC39's confirmed-link `required_fields` keys are ungated, but its shared uncertainty is essential coverage.
- Pending-render slots are handoffs, not observations. AS08–AS09 add no observations.

**Comparator rules:**

- **Structural invariants hold on every key, gated or not.** Completed ⇔ result. `pass` ⇒ null code and no unavailable prerequisites.
  - These invariants close the preparation's disclosed DC38 limitation in the future harness: a strict mutation that adds a non-null code to DC38's passing `required_fields` must fail.
  - That limitation is not evidence that codes were ever verified across paths.
- **Duplicates are rejected first.** The comparator rejects duplicate physical observation keys and duplicate JSON keys before it builds any lookup.
- **Grouping.** It groups by document plus record.
- **Failures.** It fails on undeclared discrepancies, missing or extra observations, and drift in the gated set.
- **Gated keys.** They are reported with their observed value, labeled value and decision tag, outside approved counts.
- **Causes.** A reviewed test-only table maps label `because` tokens to `unavailable_prerequisites` identifiers. It never supplies runtime answers.
- **Not compared.** Display strings, outcomes and stage outcomes.

### D12. Initial membership

"Initial stage" means each batch's generated initial composition. **DC69 is excluded:** AS10 introduces it, and it is in no initial batch. DC69 is evaluated only in a separate, explicitly constructed frozen snapshot of the AS10 composition (V4). That snapshot claims no AS10 or AS15 execution.

### D13. Owner decisions and proposals

These are recommendations. **None is adopted by this plan.** Until each decision is recorded, the D11 gated keys and the T-decisions keep every rule version provisional.

**A. Fixture-contract owner**

| Decision | Example | Recommendation | Exact clauses |
| --- | --- | --- | --- |
| R1 core (S1–S4, S6) | DC87: confirmed supplier, blank PO and PO-line cells. Decisive: DC15 under the unexecuted AS08–AS09 | Known-value reading. `required_fields` passes; `po_link` is unavailable (`missing_po`); the gate is unmet. Record that there is no development label change and that sealed compatibility is unverified | §5.4 Missing; §6 legend; §10.2 `required_fields`; §10.3 (whole); §14.6; §15 last row; §20; maintained "Required-field gate" |
| S7a | DC18 (CSV); DC16 (controlled, injected `PO-1O45`, printed `PO-1045`) | Adopt D8 rule 6 | §10.2 `po_link`; §20; maintained "Check dependencies" scenario |
| S7b | DC61 L1 (contrast with DC60) | Adopt the null-code branch of D8 rule 2, narrowly: at the repeated key only, keeping independent proven failures. Or keep DC61 L1 reported and unresolved | §10.3 sentence; §20; maintained "Required-field gate" exception |
| S5, G2 | — | Keep deferred. Neither is decided or introduced here | — |

**B. 048 test-design owner (separate from A)**

| ID | Proposal | Needed before |
| --- | --- | --- |
| T1 | Adopt the D16 conventions: the D9 metrics, including the per-metric eligibility and the corrected companion rule for `invoice_value` (revision 4), and the D11 cause mapping | Final oracle |
| T2 | Adopt, as 048 acceptance (backlog text unchanged):<ul><li>the D7 integer-only arithmetic invariant: representation, domain conversion up **and down** (redundant zeros accepted, nonzero discarded digits never rounded), signs, wire form;</li><li>the nonnegative-only line rounding;</li><li>the **new processing diagnostic** `exact_arithmetic_failed`, with its catalogue section, placement and null category (D10);</li><li>the failed-derivation propagation, including conditional per-metric omission and the three meanings of a metric that is not emitted (D7.6–D7.8);</li><li>adapter and import compatibility accepted by the 043-adapter and 039/050 consumer owners.</li></ul>This is a processing-design proposal. Existing vocabulary does not imply its acceptance | Final oracle |
| T3 | Adopt the D11 comparison and gating rules and the D12 membership | Final oracle |

**C. Other owners:**

- 047 and 048: confirm or amend D4.
- 046, 048 and 050: confirm the D11 handoffs.
- Delivery owner: the D15 route.
- An unassigned replay owner: Q1–Q9.

### D14. Proposed contract and spec edits (not applied): one owning route

**Owning change.** Edits are made only after the owner decides, in one separate contract-maintenance OpenSpec change (proposed slug `clarify-fixture-required-field-gate`). That change edits the contract clauses and carries the `synthetic-fixture-expectations` MODIFIED delta. This 048 change carries **no** maintained-spec delta and cross-links instead.

| Clause | Current text (verbatim) | Proposed replacement | Decision |
| --- | --- | --- | --- |
| §5.4 Missing, issue cell | "none; required fields are caught by the gate (§10.3)" | "none; known-value items are caught by `required_fields`, and link items by their link checks (§10.3)" | R1 |
| §6 Gate legend | "**Gate**: required for auto-clearance (§10.3)." | Append: "✓ alone marks a known-value item. A parenthetical marks a link item, satisfied by its link check rather than by the cell." | R1 |
| §10.2 `required_fields` prerequisites | "Gate fields of §6.1" | "Known-value items of §10.3" | R1 |
| §10.2 `po_link` | — | Append: "A valid `po_number` that resolves to no PO in the snapshot leaves this check `unable_to_evaluate` (`missing_po`). The source value stays present and is not reclassified as unknown." | S7a |
| §10.3 (whole) | The bullets plus "A missing gate field makes `required_fields` `unable_to_evaluate` …" | The complete PR1 replacement, quoted in full below. The old sentence is removed, and the safeguards on §5.4 findings, compatibility dependencies and §14.5 are kept | R1 |
| §10.3 (added if S7b) | — | "When a `line_number` repeats within one invoice record, the checks keyed to that line number, or whose result-determining operands come from it, are `unable_to_evaluate` with no reason code. This takes precedence over `missing_required_field` at that key only. Checks that do not depend on that key keep their own results, including proven failures elsewhere. The `repeated_line_number` finding stays open. This applies to no other structural failure." | S7b |
| §14.6, first paragraph | — | Append: "A confirmed link satisfies its link item (§10.3). It does not make an absent source value present (§7.4), or correct a malformed one." | R1 |
| §15, last row | "Missing gate field + otherwise clean" | "Missing known-value gate item + otherwise clean" | R1 |
| §20 | — | Adopted parts and date; no reviewed-development label, catalogue or golden change; sealed compatibility unverified | All adopted |

**Complete proposed §10.3 replacement for R1** (PR1 text from [prep §5.1][prep-51], verbatim; the decision is on this full text, not on a summary):

> Auto-clearance requires the gate to pass. The gate has two parts.
>
> - **Known-value items.** Invoice: `invoice_number`, `invoice_date`, `currency`, `tax`, `shipping`, `discount`, `invoice_total`. Each line: `line_number`, `item_code`, `quantity`, `unit`, `unit_price`, `line_amount`. `required_fields` evaluates only these, at their scope. An item that §5.4 classifies as unknown, whether absent or invalid, makes the check `unable_to_evaluate` (`missing_required_field`). A missing known-value item blocks auto-clear even when no other check uses it (for example `invoice_date`).
> - **Link items.** A confirmed supplier, a confirmed PO link, and a confirmed PO-line link on every line. `supplier_identity`, `po_link`, and `po_line_link` evaluate these under §10.2 and §14.6. A source reference's presence does not decide `required_fields`, and `required_fields` `pass` never shows that a link is confirmed.
>
> The gate passes only when `required_fields` and all of those link checks pass at every scope. Input findings (§5.4), compatibility dependencies (§10.2), and every other condition of §14.5 still apply. Passing the gate does not by itself clear a case.

**Proposed MODIFIED "Required-field gate" text, for the maintenance change:**

> Auto-clearance SHALL require the gate to pass. The gate SHALL consist of `required_fields` over the known-value items (invoice number, date, currency, tax, shipping, discount, total; each line's number, item code, quantity, unit, unit price, amount) and passing `supplier_identity`, `po_link` and every `po_line_link`. An unknown known-value item SHALL make `required_fields` `unable_to_evaluate` (`missing_required_field`). A source link reference SHALL NOT decide `required_fields`. [If S7b is adopted:] A `line_number` repeated within one invoice record SHALL make checks keyed to that line, or whose result-determining operands come from it, `unable_to_evaluate` with no reason code, taking precedence over `missing_required_field` at that key only. Checks independent of that key SHALL keep their own results, including proven failures. The `repeated_line_number` finding SHALL remain, and no other structural failure SHALL be affected.

**Scenarios:**

- Keep "Missing invoice date".
- Add "Blank PO with confirmed supplier".
- If S7b is adopted, add "Repeated line key", with DC60 as the contrast.
- If S7a is adopted, add "Unmatched PO reference" under "Check dependencies".

**Contradictions resolved:**

- W1–W3 and W5–W8 are resolved by these clauses.
- W9 is resolved by the MODIFIED requirement.
- W10 is resolved because the contract itself now carries the reading.
- W4 needs no edit.

All of this holds only if the complete replacement is applied.

### D15. Delivery tracking route

1. **Merge the preparation.** The preparation branch is merged through its own separately authorized workflow. Nothing is merged here.
   - If the merge keeps the commit, verify it with `git merge-base --is-ancestor 9691896… origin/main`.
   - If it is squashed, verify that `git diff 9691896 origin/main -- tasks/xSyncrAI-048.md tasks/evidence/xSyncrAI-048` is empty, or contains only separately reviewed edits.
2. **Then update the existing record.** Task 1.2 updates the existing `tasks/xSyncrAI-048.md` ("OpenSpec change: None yet") and its index row with this change's link. Until then, the missing local link is **pending**, and this change keeps the pinned links.
3. **Do not duplicate.** No second task record is created and no preparation evidence is copied.
4. **Status.**
   - The backlog, task and index stay **To Do**, with 047 as a textual blocker. The OpenSpec CLI's artifact status is not story status.
   - Planning, preparation integration, owner decisions and the D4 agreement can proceed before 047. Groups 2–9 cannot.
   - Final oracle acceptance needs all of the following: recorded decisions A and T, the maintenance change, a non-provisional rule version, and executed scoped verification.

### D16. Review findings and the sections that address them

| Finding | Closure in this revision | Sections |
| --- | --- | --- |
| F1: PDF exclusion | A path matrix splits CSV conformance, controlled-PDF conformance, PDF-origin units and real-provider handoffs. DB4 and DB16 run with their full context. Gated keys are counted by path (33/5/4). A DC38 code mutation is added | Non-Goals; D1; D11; D17 V3a–V3d; spec "Path-separated conformance"; tasks 7.x |
| F2: Precision traps (revision 3: see D18) | Context-independent conversion; integer arithmetic; a single permitted rounding with no signal; `processing_failed` with a null result; dependent checks blocked; missing and invalid values kept separate | D7; spec "Exact decimal arithmetic", "Unexpected arithmetic failure"; tasks 2.2 |
| F3: Interfaces (revision 3: see D18) | D4 marked as a proposed agreement, with supplier mismatch, candidate trust and item verification. Canonical shared identity, per-check matrix, subject grammar, typed payloads and demonstrations | D3–D6; spec "Shared result identity", "Typed findings", "Issue subjects"; tasks 1.4, 2.1, 6.x |
| F4: S7b and metrics (revision 3: see D18) | Explicit conditional precedence; S7b normative text; D16 metric formulas and emission rules; T1–T3 separated from A | D8; D9; D13; D14; spec "Result and reason-code precedence", "Conditional repeated-line exception", "Discrepancy metrics", "Metric omission" |
| F5: Verification | Carry-transition and mixed-scale tests; a lightweight 100,000-term test; algebraic cap vector; invariant review; DC69 membership; prove/source/downstream columns | D7.1–D7.5 (reference updated in revision 3); D12; D17; spec "Conformance test boundaries"; tasks 2.2, 7.3, 8.1 |
| F6: Tracking | One merge route with an ancestry or content-equivalence check; one maintenance change; status distinctions; task-reference fix | D14; D15; proposal; tasks 1.1–1.3 |

### D17. Staged verification

Implementation is blocked on 047, so V1–V6 run after it.

| Stage | What it proves | Independent source | What it does not prove (owner) |
| --- | --- | --- | --- |
| V1 Arithmetic | Exact conversion, products, sums and the single rounding on: every [prep §8][prep-8] vector; N = 9/10/11 and 999/1000/1001 maxima (carry transitions); mixed magnitudes and scales across permutations; totals with discount subtraction, zero and cancellation; legitimate `0.125 → 0.13` with no failure; the D7 paper examples (`1.2 + 0.003`, a negative variance, a negative derived total, the three metric-failure rows, a failed required operand); the revision-4 domain-conversion vectors in D19 (`40.0000`, `33.33330`, the 8-scale maximum, their fewer-digit equivalents, and the rejected `40.0001` and `33.33335` preconditions); a negative or wrong-scale input to the rounding helper is rejected; an injected conversion loss → `processing_failed`, null result, dependents blocked, independents retained. A lightweight 100,000-term integer test, with its cost reported. The per-invoice-cap vector checked algebraically (k-term identity plus the closed form), without materializing lines | Hand-derived values; a reviewed integer reference | Exactness at arbitrary size. That rests on the D7.1–D7.5 invariant review (V5), not on test counts |
| V2 Per-check units | Predicate semantics: §11.2 F1a–F5c, Z1, Z2, Z7; §12.7 R2-a–d2, C01, C02, R5-X, D4-a–c; §13 scopes; §15 combinations; the D6 demonstrations; D8 precedence with DC60/DC61-shaped inputs | Contract tables and constructed inputs, no labels | Label conformance; fixture coverage |
| V3a CSV conformance | Rule output equals the labels for every non-gated key in the v0.1 and v0.2 initial compositions; cohorts reported separately | Generated labels (017/020; prep review; single-author caveat) | Extraction, outcomes, replays, held-out |
| V3b Controlled-PDF conformance | Rules over PDF-origin normalized fields: DC16 injected value against the printed citation; DC38's unverified item does not narrow scope; DC39's coverage is unable | Rendered controlled labels (018) | Provider extraction quality; replay Q4 (AS05/AS06) |
| V3c PDF-origin provenance units | PDF references pass through unchanged; printed text is never rewritten to match an extracted value | Constructed inputs; renderer "three truths" | Real extraction |
| V3d Real-provider paths | **Not executed by 048** | — | 046 extraction; 050 end-to-end; 064 held-out |
| V4 Changed frozen inputs | DB23 with DC78 rejected (demand 60 ≤ 80; DC78 kept in duplicate history); DB21 unchanged after a resolution; DB1 plus DC69 in a constructed AS10-composition snapshot (DC69 `required_fields` and `duplicate_detection` unavailable, as manifest AS15 states; other DB1 keys hand-derived from §13) | Hand derivation; manifest AS15 | Authorized decisions, staleness, rerun order, import, AS10/AS15 execution (replay owner, 039–041) |
| V5 Isolation and invariant | No imports from `synthetic`, `tasks`, evaluation paths or `validate_preparation`; no `decimal` import, no `float` conversion or literal, and no true division `/` anywhere in `src/rules` (the single integer route, D7.1). These static checks are guards only; exactness rests on the recorded D7.1–D7.5 invariant review; labels opened only by the comparator; emails absent from rule input | Static tests; the recorded review | Deployment isolation (019) |
| V6 Adapter and regression | Mapping to 043 logical `checks` and lineage; correlation and acyclicity; 044 suites and contracts unchanged | Existing suites | Graph wiring (050) |

**Linked preparation scenarios.** These are linked, not duplicated:

- V1: [3][s3], [7][s7]
- V2: [2][s2], [4][s4], [5][s5], [6][s6], [7][s7], [9][s9], [10][s10]
- V3a: [1][s1]–[14][s14]
- V4: [6][s6], [13][s13]
- V5: [14][s14]

The preparation validator is neither imported, copied nor treated as an oracle. Its DC38, anchor-document and sealed-compatibility limits remain in force.

### D18. Revision 3: open findings F2–F4 from the re-review

This revision answers the [re-review addendum][rereview]. Each entry gives the defect with a counterexample, the revised text, why the revision resolves the counterexample, and what still needs a decision.

**F2: arithmetic design**

| Part | Record |
| --- | --- |
| Defect and counterexamples | (a) The scale and sign rules were implicit: "the product has scale 7" holds only after alignment to 3 and 4, and `1.2 + 0.003` had no stated alignment rule. (b) `divmod(p, 10**5)` maps `-1250000` at scale 7 to `-12`, where signed half-up gives `-13`. (c) D7.3 allowed a Decimal quantize while V5 and task 8.2 rejected any context arithmetic. (d) "Every consuming check or metric is `processing_failed`" gave metrics an undefined state, and could erase a proven price `fail` when only the optional variance failed |
| Revised text | D7.1: signed `(c, s)` pairs, built by string splitting; integers are the only route, with no `decimal` and no float. D7.2: rescaling up and down. D7.3: alignment for sums and differences, scale addition for products, signs preserved. D7.4: sign-preserving canonical wire form. D7.5: the rounding helper accepts only a nonnegative product at scale 7 and rejects anything else. D7.6–D7.8: failed-derivation diagnostics; result-determining operands per check; metrics omitted with `metric_omissions`. Paper examples follow D7. Spec: "Exact decimal arithmetic", "Single permitted rounding", "Unexpected arithmetic failure", "Metric omission". Tasks 2.2 and 8.2 match |
| Why the counterexamples are resolved | (a) `1.2 + 0.003` aligns to scale 3 and gives `1.203`. A negative total and a negative variance stay exact and signed. (b) The signed tie input can no longer reach the helper: it is rejected as a precondition violation. Valid products are positive (§5.3). (c) One route is left, and the V5 static check matches it. (d) Metrics have no result; they are omitted with a diagnostic. A check fails processing only when a result-determining operand fails, so the price `fail` stands |
| Still required | **T2 owner decision**: adopt or amend the invariant, the rounding restriction, the propagation rule and the new diagnostic code (D10). Not adopted here |

**F3: interface semantics**

| Part | Record |
| --- | --- |
| Defect and counterexamples | (a) No PO-line subject existed, so one case short on `PO-7:1` and `PO-7:2` produced two issues with the same (case, `receipt_coverage_shortfall`, subject). (b) The batch identity could not express a PO `currency` field finding. Rows numbered 1, 1, 2, 2 both mapped to `invoice\|repeated_line_number`. Row ordinals in line subjects implied that ambiguous lines were distinct. (c) `repeated_mapping` lacked the mapped PO line, member lines and evidence, so D4-a's 40 units of potential demand could not be placed. The C1 and C2 assumptions were not inspectable |
| Revised text | D6 grammar: `po_line:PO:PL` subjects whose scope content carries the canonical `shared_subject`; reference findings `ref:kind:refkey[:F]\|code`, with reference-field payloads in the D5 matrix; `repeated_line_number` qualified by the repeated number; row ordinals in citations only; an argument that the delimiters cannot collide. D4: a repeated-mapping payload and a candidate `trust_basis` with C1/C2/C3. Four new demonstrations. Spec: "Issue subjects", "Typed findings", "Frozen-context rule evaluation", "Shared PO-line observations" |
| Why the counterexamples are resolved | (a) The two issues now differ: `po_line:PO-7:1\|…` and `po_line:PO-7:2\|…`. (b) `ref:po:PO-9:currency\|unsupported_currency` is expressible, and the two repeated numbers give two findings, one per number. (c) The supplied mapping names PO-1045/L1 and both member lines, so 15 + 40 ≤ 60 is evaluated on that line only |
| Still required | **047 and 048 agreement** on the completed D4 (still proposed, not agreed). **039 and 050 acceptance** of the shared-result and PO-line-issue import mapping |

**F4: precedence**

| Part | Record |
| --- | --- |
| Defect and counterexamples | (a) "Proven fail first" could treat a failed derivation, or a discrepancy on an ambiguous repeated line, as proof. (b) D7 said every consumer becomes `processing_failed`, which could erase a proven price `fail` whose variance alone failed. (c) The proposed S7b contract text did not preserve independent failures. (d) `exact_arithmetic_failed` was presented as supported by existing vocabulary |
| Revised text | D8: a definition of a proven failure (result-determining operands known, trustworthy, exactly derived and attributable to the observation's own scope); one ordered list (failed derivation → repeated key → proven fail → R1 S4 → R1 S2 → S7a → other prerequisite → pass); and the precedence examples. The same S7b qualification appears in D8, D14 (the §10.3 sentence and the MODIFIED requirement) and the spec "Conditional repeated-line exception". D10 and D13 name `exact_arithmetic_failed` as a **new processing diagnostic** under T2. D14 quotes the complete PR1 §10.3 replacement |
| Why the counterexamples are resolved | (a) A failed derivation is rule 1, and ambiguous-key operands are rule 2; neither can reach rule 3. (b) Variance is not result-determining for the price check, so the `fail` stands and the metric is omitted. (c) "Checks independent of that key keep their own results" now appears in every location. (d) The code is identified as new, together with its placement, category and propagation |
| New policy identified | `exact_arithmetic_failed` and the treatment of failed derivations and metrics: a **processing-design proposal under T2**, not business policy and not a contract amendment. Rule 2's *unavailability* is current behavior (§7.1, §10.2, D16 item 5); only its null code is S7b. No other new policy is introduced. S5 and G2 stay deferred |
| Still required | **Fixture-contract owner**: R1 (on the complete §10.3 text), S7a and S7b. **T2 owner**: the processing diagnostic and its propagation. **T1 and T3** are unchanged |

**Impact on F1, F5 and F6 (the accepted findings).**

- **F1.** The 33/5/4 path inventory, the gated keys and the handoffs are unchanged. Dropping row ordinals from line subjects changes no gated key, because keys are (path, case, scope, check).
- **F5.** V1 adds the paper examples and the check that the rounding helper rejects bad inputs. V5's static check is narrowed to "no `decimal` import, no float" to match the single route. D16's F5 row now references D7.1–D7.5 instead of D7.2. No layer, membership rule or boundary changed.
- **F6.** The merge route, the pending link, the single maintenance change and the statuses are unchanged.

### D19. Revision 4: closure of F2 and F4

This revision answers the [closure addendum][closure], which found F3 closed and left F2 and F4 open. Only those two findings change here.

**F2: valid redundant-zero inputs at the conversion boundary**

- **Before (revision 3).** D7.2 rescaled validated inputs only up and said they "never need rescaling down". The reviewer's quantity `40.0000` therefore stayed `(400000,4)`. A product with a price at scale 4 would be at scale 8, and the scale-7 rounding helper would reject a valid input.
- **After.** D7.2's domain conversion rescales exactly up or down to scales 3, 4 and 2. Redundant zeros are accepted; a nonzero discarded digit is never rounded, because §5.4 classifies it as `excess_precision` upstream, and a violated precondition is a derivation failure. Every product is therefore at scale 7.

| Input (domain) | Parsed | Converted | Outcome |
| --- | --- | --- | --- |
| Quantity `40.0000` (3) | `(400000,4)` | Down 1, remainder 0 → `(40000,3)` | Valid |
| Equivalent quantities `40.000`, `40.0`, `40` (3) | `(40000,3)`, `(400,1)`, `(40,0)` | → `(40000,3)` | Valid, the same value |
| Price `33.33330` (4); equivalent `33.3333` | `(3333330,5)`; `(333333,4)` | → `(333333,4)` | Valid |
| Quantity `999999999999.99900000` (3) | `(99999999999999900000,8)` | Down 5, remainder 0 → `(999999999999999,3)` | Valid |
| Money `4000.000` (2); quantity `0.0010` (3) | `(4000000,3)`; `(10,4)` | → `(400000,2)`; `(1,3)` | Valid |
| Quantity `40.0001`, price `33.33335`, quantity `0.0005` | — | Nonzero remainder | Invalid. 046 reports `excess_precision` (contract F5b/F5c), and the value never reaches rules. If it did, the derivation would fail and not be rounded |
| Product `40.0000 × 33.33330` | `(40000,3) × (333333,4)` | `(13333320000,7)` → half up → `(133333,2)` | Expected line amount `1333.33` |

**F4: one metric failure must not suppress another metric**

- **Before (revision 3).** The "Metric omission" scenario and the D7 paper example said a failed variance omits both `price_variance` and its accompanying `invoice_value`, unconditionally. In the reviewer's example (quantity 60, prices 105/100, limit 50, one confirmed participant) that would drop `invoice_value` 6300, even though `unsupported_quantity_value` 1050 still requires it as a companion.
- **After.**
  - D7.8 and D9 decide each metric from its own derivations and eligibility. `invoice_value` is emitted whenever its own derivation succeeded and another line metric is actually emitted.
  - The reviewer's example now emits `unsupported_quantity_value` 1050, `invoice_value` 6300 and `po_line_shortfall` 10. Only `price_variance` is recorded as computation failed. Both check results stay `fail`.
  - When the variance is the only eligible metric, `invoice_value` is simply not eligible, and nothing is recorded for it.
  - The three meanings of a metric that is not emitted (not eligible, unavailable, computation failed) are kept distinct and never read as zero.

**Still pending (unchanged):**

- T1 for the metric conventions, including the corrected companion rule.
- T2 for the conversion invariant, the processing diagnostic and the conditional omission, together with adapter and 039/050 import compatibility acceptance.
- The 046/047/048 agreement that inputs arrive as validated text with raw text kept separately (D4).
- The R1, S7a and S7b decisions.

None is adopted here.

**Effect on the accepted scope:**

- **F3:** identities and interfaces are unchanged.
- **F1:** the 33/5/4 inventory is unchanged.
- **F5:** V1 gains the conversion vectors and metric rows, and V5's guard wording is sharpened; no layer or boundary changes.
- **F6:** unchanged.

## Risks / Trade-offs

- [047's semantics differ from D4] → amend this plan through review. Adapters never fabricate missing information.
- [Decisions remain open] → keys stay gated and the version provisional. Non-gated keys are still tested strictly.
- [The single-author oracle could share a misconception with the rules] → V2 uses contract tables, and disagreements are resolved against the contract, never by editing labels.
- [Gated sets could hide regressions] → the set is a declared constant, and drift fails.
- [Real-provider paths stay untested until 050] → the handoff is explicit and named in D1/D11. No claim is made.
- [Sealed labels may not fit R1] → recorded as unverified. 064 owns this.

## Migration Plan

The change is additive: a new package and new tests. Rollback means removing the package. Contract and spec edits go only through the D14 maintenance change.

## Open Questions

None that change the spec, approach or tasks. File names and test-size constants are implementation details.

[review]: ../../../tasks/evidence/xsyncrai-048-independent-planning-review.md
[rereview]: ../../../tasks/evidence/xsyncrai-048-independent-rereview-addendum.md
[closure]: ../../../tasks/evidence/xsyncrai-048-independent-closure-addendum.md
[closure4]: ../../../tasks/evidence/xsyncrai-048-independent-revision-4-closure-addendum.md
[provenance]: ../../../tasks/evidence/xsyncrai-048-rules-plan-review-provenance.md
[prep]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md
[prep-51]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#51-r1-required_fields-wording-against-the-reviewed-labels
[prep-7]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#7-replay-responsibilities-and-the-remaining-integration-gap
[prep-8]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#8-implementation-requirement-decimal-precision-at-the-valid-schema-boundaries
[valrep]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/validation-report.md#r1-inventory-by-path-scope-and-raw-link-state
[s1]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#scenario-1-clean-control
[s2]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#scenario-2-price-differs-below-a-cent
[s3]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#scenario-3-rounding-boundaries
[s4]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#scenario-4-offsetting-line-errors
[s5]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#scenario-5-cumulative-receipts-pass-across-two-invoices
[s6]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#scenario-6-three-invoices-contend-for-receipts
[s7]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#scenario-7-po-ceiling-and-exact-quantity-limits
[s9]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#scenario-9-duplicate-invoices-and-two-different-kinds-of-pass
[s10]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#scenario-10-two-candidate-po-lines
[s13]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#scenario-13-multiple-blockers
[s14]: https://github.com/xSyncrAI/planning/blob/9691896671f5c8804639e4663c18f679c59b31dd/tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md#scenario-14-email-supplies-context-not-authority
[contract]: ../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md
[d043]: ../../../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md
[c044]: ../archive/2026-11-15-build-credential-free-business-graph/design.md
