# xSyncrAI Synthetic Fixture Contract v0.1

Procure-to-pay Business Pack · Story [xSyncrAI-016](../../tasks/xSyncrAI-016.md) · Draft, interface alignment pending

## 1. Status and authority

This contract defines the synthetic fixture inputs, expected labels, and evaluation boundaries for fixture version v0.1. Its requirements are specified in the OpenSpec change [`define-synthetic-fixture-contract`](../../openspec/changes/define-synthetic-fixture-contract/proposal.md), and its rationale and rejected alternatives are in the [design](../../openspec/changes/define-synthetic-fixture-contract/design.md). The case inventory is in the [fixture manifest](xSyncrAI-Fixture-Manifest-v0.1.md).

- **Fixture contract, not product policy.** Rules marked *fixture assumption* apply to v0.1 fixtures only. They do not settle product-wide tolerances, amendment authority, review authority, or input support.
- **Logical, not physical.** This contract defines logical types, keys, and semantics. Physical precision, identifier formats, storage, and API enum names are open interface dependencies (§17). Their alignment is **pending**, and no agreement with the owning stories is implied.
- **Not implemented.** No generator, adapter, migration, endpoint, or test harness exists for this contract. Service-owned mechanisms in §17.3 are requirements for other stories, not verified behavior.
- The [business-scenario draft](xSyncrAI-MVP1-Business-Scenarios.md) remains the example companion. For fixture v0.1 this contract supersedes the draft's proposed fixture conventions as listed in §18.

## 2. Acceptance coverage

Story 016 acceptance: *"Document record schemas, supported layouts, expected outcomes, linked IDs, exception combinations, receipt-allocation rules, and split boundaries."*

| Acceptance area | Where defined | Inventory |
| --- | --- | --- |
| Record schemas | §4 types, §5 value rules, §6 record fields | Manifest structural and boundary cases |
| Supported layouts | §8 CSV, PDF, EML; open item O1 | Manifest paths and layouts; FC01 |
| Expected outcomes | §10 checks, §11 arithmetic, §13 duplicates, §14 decisions and outcomes, §16 label schema | Every manifest case and action step |
| Linked IDs | §7 identities, keys, occurrences, links; §9 provenance | Manifest families, batches, key-conflict cases |
| Exception combinations | §15 | Manifest combination cases |
| Receipt-allocation rules | §12 coverage, PO ceiling, demand, candidates, scoped uncertainty | Manifest coverage/demand cases |
| Split boundaries | §19, with the manifest split plan | Manifest families, batches, held-out plan |

## 3. Scope, fixture assumptions, and limitations

| Topic | v0.1 rule |
| --- | --- |
| Organization and currency | One organization; USD only |
| Units | `EA` and `BOX`; no conversion |
| Invoice structure | Multi-line; at most one PO per invoice; each confirmed invoice line maps to one line of that PO |
| Purchase orders | *Fixture assumption:* every PO is open and has one version |
| Receipts | *Fixture assumption:* every receipt line is a posted goods receipt with positive quantity |
| Tolerance | Zero for unit price and quantity (policy choice); rounding per §11 |
| Inputs | Synthetic only; no real business data |

Outside v0.1, and classified explicitly rather than discarded when encountered: returns and reversals, PO lifecycle changes, PO amendments, multi-PO invoices, unit conversion, credit notes, non-USD currencies, image-only or multi-page PDFs, HTML or multipart email.

Declared limitations:

- **L1.** There is no cross-batch invoice history. Coverage is evaluated within the frozen batch registry. No claim of global receipt availability or production-safe cumulative coverage is made.
- **L2.** Candidate completeness rests on the closed-world fixture assumptions in §12.5.
- **L3.** Duplicate detection uses exact, case-sensitive invoice numbers. There is no fuzzy matching (§13).
- **L4.** Receipt dates are not compared with invoice dates. Reconciliation is against the current frozen snapshot, not as of the invoice date (§12.1).
- **L5.** These assumptions are not applied to arbitrary uploaded records.

## 4. Logical types

Physical precision, lengths, and storage types are pending (M1, M2).

| Type | Definition |
| --- | --- |
| `id` | Non-empty string; exact, case-sensitive comparison; characters `A–Z a–z 0–9 - _ / .`; leading or trailing whitespace is malformed, never trimmed. Maximum length pending (M2). |
| `int+` | Integer greater than 0 |
| `qty` | Decimal, at most 3 meaningful decimal places |
| `price` | Decimal, at most 4 meaningful decimal places |
| `money` | Decimal, at most 2 meaningful decimal places, USD |
| `date` | `YYYY-MM-DD`, a valid calendar date |
| `currency` | ISO 4217 code; only `USD` is supported in v0.1 |
| `unit` | `EA` or `BOX` |
| `text` | UTF-8 free text; maximum length pending (M2) |

## 5. Value rules

### 5.1 Canonical numeric lexical form

Structured CSV values and normalized extraction output must match:

```
^-?(0|[1-9][0-9]*)(\.[0-9]+)?$
```

The form permits no exponent, plus sign, currency symbol, thousands separator, internal or surrounding whitespace, `.5`, `5.`, `NaN`, or `Infinity`. Leading zeros (for example `007`) are rejected as a **canonical CSV format choice**, not as a business-validity rule. A syntactically valid negative number is **not** malformed; it is classified by domain (§5.3).

PDF and EML source text may contain formatting such as `$4,000.00`. The raw text is preserved and normalized to an unambiguous decimal (`4000.00`). If normalization would be ambiguous, the value is unknown and is never invented.

### 5.2 Scale (value-based)

Redundant trailing zeros are accepted; meaningful excess precision is not rounded.

| Raw value | Field | Result |
| --- | --- | --- |
| `40.000`, `40.0000` | quantity | Valid, equals 40 |
| `40.0001` | quantity | Excess precision; raw preserved; value unknown |
| `33.33330` | unit price | Valid, equals 33.3333 |
| `33.33335` | unit price | Excess precision; raw preserved; value unknown |

### 5.3 Domains

| Field | Supported domain | Outside domain |
| --- | --- | --- |
| `quantity`, `ordered_quantity`, `received_quantity` | greater than 0 | `unsupported_input` |
| `unit_price` (invoice and PO) | greater than 0 | `unsupported_input` |
| `line_amount` | greater than or equal to 0 (0.00 is valid when a positive product rounds to zero) | negative is `unsupported_negative_amount` (credit note) |
| `tax`, `shipping`, `discount`, `invoice_total` | greater than or equal to 0 | negative is `unsupported_negative_amount` |
| `currency` | `USD` | `unsupported_currency` |
| `unit` | `EA`, `BOX` | `unsupported_input` |

### 5.4 Value classification

| Class | Detection | Field becomes | Issue category and code | Effect |
| --- | --- | --- | --- | --- |
| Present | Valid lexical form, scale, and domain | Value | — | — |
| Missing | Blank CSV cell, field absent in PDF, header absent in EML | unknown | none; required fields are caught by the gate (§10.3) | Dependent checks `unable_to_evaluate` |
| Malformed | Fails §5.1, invalid date, whitespace-padded `id` | unknown; raw preserved | input validation / `malformed_value` | Dependent checks `unable_to_evaluate`; blocks auto-clear |
| Excess precision | Valid lexical form, meaningful digits beyond scale | unknown; raw preserved | input validation / `excess_precision` | Same as malformed |
| Unsupported | Valid form and scale, outside v0.1 domain | Value preserved | unsupported input / code per §5.3 | Dependent checks `unable_to_evaluate`; blocks auto-clear |

An absent field is never a precision failure. A missing tax, shipping, or discount is unknown, never zero. No v0.1 layout defines omission as zero.

**Examples:**

| Raw | Class |
| --- | --- |
| `1,000`, `$5`, `1e3`, `.5`, `007` | Malformed |
| `-50.00` as `line_amount` | Unsupported credit note |
| `EUR` as `currency` | Unsupported currency |
| Blank `tax` | Missing; tax unknown |

## 6. Record schemas

Column conventions:

- **Level** is header (H) or line (L).
- **S** (structural): if blank, malformed, or excess-precision, the record or line is unusable and a validation issue is recorded.
- **Gate**: required for auto-clearance (§10.3).
- **Blank** means unknown unless the field is S.

### 6.1 Invoice (CSV columns in this order)

| Column | Level | Type | S | Gate | Notes |
| --- | --- | --- | --- | --- | --- |
| `source_invoice_record_id` | H | `id` | ✓ | — | Groups rows; unique within the declared source or batch scope (§7.1) |
| `invoice_number` | H | `id` | | ✓ | Duplicate key (§13) |
| `supplier_id` | H | `id` | | ✓ (confirmed supplier) | Source-provided; validated before confirmation |
| `supplier_name` | H | `text` | | | Raw; never confirms or excludes a supplier |
| `remit_to_address` | H | `text` | | | Optional supporting evidence; not identity or authority |
| `po_number` | H | `id` | | ✓ (confirmed link) | Blank means no PO reference |
| `invoice_date` | H | `date` | | ✓ | |
| `currency` | H | `currency` | | ✓ | |
| `tax` | H | `money` | | ✓ | Explicit header amount |
| `shipping` | H | `money` | | ✓ | Explicit header amount |
| `discount` | H | `money` | | ✓ | Explicit header amount; subtracted |
| `invoice_total` | H | `money` | | ✓ | |
| `line_number` | L | `int+` | ✓ | ✓ | Unique within the record |
| `po_line_number` | L | `int+` | | ✓ (confirmed link) | Blank means candidates are used (§12.5) |
| `item_code` | L | `id` | | ✓ | |
| `quantity` | L | `qty` | | ✓ | |
| `unit` | L | `unit` | | ✓ | |
| `unit_price` | L | `price` | | ✓ | |
| `line_amount` | L | `money` | | ✓ | Stated amount |

### 6.2 Supplier (`suppliers.csv`)

| Column | Type | S | Notes |
| --- | --- | --- | --- |
| `supplier_id` | `id` | ✓ | Logical key |
| `supplier_name` | `text` | ✓ | |
| `email_domain` | `text` | | Optional; a linking hint only, never authentication |
| `remit_to_address` | `text` | | Optional; trusted synthetic reference for the A1 review procedure (§14.6) |

### 6.3 Purchase order line (`purchase_orders.csv`, one row per PO line, header fields repeated)

| Column | Type | S |
| --- | --- | --- |
| `po_number` | `id` | ✓ |
| `supplier_id` | `id` | ✓ |
| `po_date` | `date` | |
| `currency` | `currency` | ✓ |
| `po_line_number` | `int+` | ✓ |
| `item_code` | `id` | ✓ |
| `description` | `text` | |
| `ordered_quantity` | `qty` | ✓ |
| `unit` | `unit` | ✓ |
| `unit_price` | `price` | ✓ |

The logical key is `po_number + po_line_number`. Repeated PO header values must agree.

### 6.4 Receipt line (`receipts.csv`, one row per receipt line)

| Column | Type | S |
| --- | --- | --- |
| `receipt_id` | `id` | ✓ |
| `receipt_line_id` | `int+` | ✓ |
| `receipt_date` | `date` | |
| `supplier_id` | `id` | ✓ |
| `po_number` | `id` | ✓ |
| `po_line_number` | `int+` | ✓ |
| `item_code` | `id` | ✓ |
| `received_quantity` | `qty` | ✓ |
| `unit` | `unit` | ✓ |

The logical key is `receipt_id + receipt_line_id`. One receipt may cover several PO lines. `receipt_date` is metadata only (L4).

Examples:

- `RCV-301` line 1 (PO-1045/L1, 30 units) and line 2 (PO-1045/L2, 6 units) are two receipt-line records.
- A receipt line with a blank `po_line_number` is unusable evidence. A validation issue is recorded, and its quantity is never treated as zero.

### 6.5 Supplier email (EML)

| Element | Required | Notes |
| --- | --- | --- |
| `From` | ✓ | Unauthenticated metadata; confers no identity or authority |
| `Date` | ✓ | RFC 5322 date with time zone |
| `Message-ID` | ✓ | |
| `To`, `Subject` | | |
| Body (`text/plain`, UTF-8) | ✓ | Free text interpreted semantically; claims are evaluation targets |

## 7. Identities and linked IDs

### 7.1 Invoice records

- Rows are grouped by `source_invoice_record_id`, never by `invoice_number`.
- Different record IDs may represent duplicate business invoices; both are preserved.
- Repeating a record ID in several rows does not create another invoice.
- Repeated header values must agree. A conflict is a `record_structure_conflict` issue, and no value is chosen silently.
- A repeated `line_number` within a record is a `repeated_line_number` issue. Lines are not double-counted, and no second record is created.
- Header amounts are counted once per invoice.

### 7.2 Reference keys

Supplier, PO-line, and receipt-line keys are **scoped logical identities** within a snapshot. They are not necessarily database constraints on raw intake; physical uniqueness is pending (M2).

- Identical repeated rows count once.
- Conflicting rows with the same key are all preserved with provenance, raise `reference_key_conflict`, and block the affected checks.

### 7.3 Reference relationships

Before a reference record is used:

- A PO's supplier must resolve to a supplier record.
- A receipt line's supplier, PO line, item, and unit must agree with the referenced PO line.

A conflict raises `reference_relationship_conflict` and stays visible. The record is not used, and dependent checks cannot claim complete coverage.

### 7.4 Source-provided references and links

`supplier_id`, `po_number`, `po_line_number`, and `item_code` on invoices are raw source references. Runtime marks a link confirmed only after validating it against reference evidence, or after a reviewer confirms it (§14.6). Confirmation state never comes from labels.

A present-but-unconfirmed reference keeps its raw value, and its matching state is recorded separately.

### 7.5 Ingestion occurrences

Each fixture ingestion is an occurrence with its own `occurrence_id`. The harness submits each occurrence idempotently, for example using `occurrence_id` as an idempotency key or an equivalent mechanism agreed under M9. A retry therefore creates no new record. Storage may deduplicate identical bytes, but occurrences, documents, and source records remain distinct.

Content hashes identify bytes, not business invoices or ingestions. The required intake interface is pending (M9).

### 7.6 Application identifiers

Source IDs are distinct from application UUIDs. The mapping is pending (M2).

## 8. Supported layouts

### 8.1 CSV (all record types)

- UTF-8, comma delimiter, RFC 4180 quoting (double quotes, `""` escape), and a header row with the exact column names in the order given in §6.
- ISO dates; canonical numerics (§5.1); blank cell means missing.
- Invoice and PO files have one row per line with header fields repeated.

**Two-line invoice:**

```
source_invoice_record_id,invoice_number,supplier_id,supplier_name,remit_to_address,po_number,invoice_date,currency,tax,shipping,discount,invoice_total,line_number,po_line_number,item_code,quantity,unit,unit_price,line_amount
SIR-0001,INV-2001,SUP-NS1,Northstar Supply Co,"14 Harbor Way, Unit 3",PO-1045,2026-10-01,USD,0.00,0.00,0.00,4250.00,1,1,ITM-100,40,EA,100.0000,4000.00
SIR-0001,INV-2001,SUP-NS1,Northstar Supply Co,"14 Harbor Way, Unit 3",PO-1045,2026-10-01,USD,0.00,0.00,0.00,4250.00,2,2,ITM-200,10,EA,25.0000,250.00
```

**Error examples:**

- A conflicting header (second row `invoice_date` = `2026-10-02`) raises `record_structure_conflict`; the date is unknown.
- A repeated line number (second row `line_number` = `1`) raises `repeated_line_number`.
- A missing tax (blank `tax` in both rows) leaves tax unknown, and the total check is `unable_to_evaluate`.

### 8.2 Invoice PDF

| | P1 "classic" | P2 "variant" |
| --- | --- | --- |
| Header | Top-left: `Invoice No:`, `Invoice Date:`, `PO Number:`, `Supplier ID:`, supplier name, remit-to | Right column: `Bill #`, `Dated`, `Purchase Order Ref`, `Vendor Code`, supplier name, remit-to |
| Line table | `Line, PO Line, Item, Qty, Unit, Unit Price, Amount` | `No., Item, Description, Qty, Unit, Price, PO Line, Total` |
| Totals | Bottom-right: `Subtotal, Tax, Shipping, Discount, Total` | Same fields with different labels and positions |

Constraints on both layouts:

- A text layer is required; one invoice per file; one page; at most 5 lines; no rotation; no images.
- Extraction targets are the invoice fields of §6.1 except `source_invoice_record_id`, which the harness assigns per occurrence. Both layouts print `line_number` (P1 `Line`, P2 `No.`) as an extracted source value. A row position generated by an extractor is not a source line number and never substitutes for it. Descriptions and subtotals are display-only.
- In negative fixtures, a missing field is absent from the document even though the standard layout prints it. For example, tax is not printed when the fixture omits it.

### 8.3 Supplier email (EML)

RFC 5322, single-part `text/plain`, UTF-8, no HTML, no attachments.

```
From: billing@northstar-supply.example
To: ap@owner-org.example
Date: Tue, 22 Sep 2026 09:14:00 -0400
Subject: Price update for ITM-100
Message-ID: <ns-0922-001@northstar-supply.example>

Effective October 1, 2026 the unit price for ITM-100 will be $105.00.
```

### 8.4 TXT (open item O1)

TXT is an allowed intake file type. For fixture v0.1, a TXT file yields an explicit `unsupported_layout` result and is never parsed evidence. Whether TXT is a supported email layout product-wide is **open** with story 024. Feature 1 mentions "saved email text", so EML-only is not settled for the product.

## 9. Provenance

Every reference carries `text_raw` (exact source text) and, where cited, `text_normalized` (NFC with whitespace collapsed, used only for citation matching).

| Source | Reference fields | Example |
| --- | --- | --- |
| CSV | `occurrence_id`, `record_number` (1-based CSV record count including the header record), `column`, `text_raw` | First data row quantity: `record_number` 2, `column` `quantity`, `text_raw` `40` |
| PDF | `occurrence_id`, `page` (1-based), `text_raw`; optional `bboxes` when the path produces them, as `[x0, y0, x1, y1]` in PDF points, origin at the top-left of the CropBox, y increasing downward | `Invoice No: INV-2001` gives target `text_raw` `INV-2001` on page 1; if a box is recorded, it surrounds `INV-2001` only |
| EML header | `occurrence_id`, `header`, `text_raw` | `Date`, `Tue, 22 Sep 2026 09:14:00 -0400` |
| EML body | `occurrence_id`, `char_start`, `char_end` (code points, 0-based, end exclusive) on the canonical body, plus `text_raw` | `$105.00` in the example body gives offsets 61–68 |
| Derived value | `snapshot_id`, `inputs` (source references), `rule_version` | Coverage cites each contributing receipt line and invoice line |

The canonical EML body is decoded according to `Content-Transfer-Encoding` and charset, with CRLF and lone CR converted to LF and no other normalization. The example body has no line breaks before the amount, so the offsets are unaffected by newline handling.

Expected-provenance rules:

- **Support requires the source text, not just the location.** A reference must carry the cited source text (`text_raw`, or the cell/header/span value). Evaluation verifies that this text supports the cited value or claim, for example that the cited span contains `105.00` for a claimed new price. Document, page, or record identity alone does not establish support.
- **Bounding boxes are optional localization diagnostics.** A runtime provenance reference is complete without them when it carries the location and supporting source text. Expected targets record boxes so that localization can be scored, separately from support, when a path produces boxes.
- **Targets cover the value only**, never its label. Where boxes are recorded, a value spanning several lines (for example a remit-to address) has one box per line. A label's location may be recorded for diagnostics but is not scored.
- **Negative fixtures:** an intentionally missing field has expected value `unknown` and expected provenance `absent`. Extracting a value for it counts as inventing a value.
- **Runtime boundary:** runtime receives operational metadata (occurrence and document identities, file locations, snapshot composition) and derives its own provenance. Expected provenance is a label (§19.4).

Provenance storage is pending (M8). Scoring is defined in the [manifest](xSyncrAI-Fixture-Manifest-v0.1.md) §11.

## 10. Checks

### 10.1 Results and execution states

| Dimension | Values |
| --- | --- |
| Check execution state | `not_run`, `pending`, `processing_failed`, `completed` |
| Check result (only when completed) | `pass`, `fail`, `unable_to_evaluate`, `not_applicable` |

- A missing prerequisite yields `unable_to_evaluate`.
- `not_applicable` is reserved for explicit policy non-applicability; v0.1 declares no such case.
- Unsupported conditions are issue categories, not results. When an unsupported condition is established (for example, unit `BOX` vs PO unit `EA`, or currency `EUR`), the compatibility check that detects it is `fail` with an unsupported issue category. Checks that depend on compatibility are `unable_to_evaluate`. The issue category, not the result, decides the metric bucket, so these failures never count as business exceptions.
- A check that did not complete is never reported as `pass` or as an ordinary `fail`.
- A failure proven by sufficient trustworthy evidence stays `fail` regardless of uncertainty elsewhere.

API enum names are pending (M7).

### 10.2 Check catalogue and dependencies

| Check | Scope | Prerequisites | When a prerequisite is unknown | Runs without supplier/PO | Failure code (fixture vocabulary) |
| --- | --- | --- | --- | --- | --- |
| `record_structure` | invoice | S fields, header agreement, unique line numbers | — | ✓ | `record_structure_conflict`, `repeated_line_number` (input) |
| `input_validation` | field | Raw value | — | ✓ | `malformed_value`, `excess_precision` (input); unsupported codes per §5.3 |
| `required_fields` | invoice, line | Gate fields of §6.1 | `unable_to_evaluate` (`missing_required_field`) | ✓ | — |
| `currency_supported` | invoice | `currency` | `unable_to_evaluate` | ✓ | `unsupported_currency` (unsupported) |
| `supplier_identity` | invoice | `supplier_id` matching exactly one supplier, or reviewer confirmation (§14.6) | `unable_to_evaluate` (`supplier_unresolved`) | ✓ | — |
| `po_link` | invoice | Confirmed supplier, `po_number`, PO supplier equal to invoice supplier | `unable_to_evaluate` (`missing_po`) | | `po_supplier_mismatch` |
| `duplicate_detection` | invoice | Confirmed supplier and `invoice_number` for this case and the full registry (§13) | `unable_to_evaluate` within the uncertainty scope | ✓ (no PO needed) | `possible_duplicate` |
| `invoice_total_arithmetic` | invoice | All stated line amounts, tax, shipping, discount, total | `unable_to_evaluate` | ✓ | `invoice_total_mismatch` |
| `line_arithmetic` | line | `quantity`, `unit_price`, `line_amount` | `unable_to_evaluate` | ✓ | `line_arithmetic_mismatch` |
| `po_line_link` | line | `po_link` pass; `po_line_number` or trustworthy candidates; item agreement. **Not unit.** | `unable_to_evaluate` | | `po_line_item_mismatch` |
| `unit_compatibility` | line | Invoice unit and PO-line unit | `unable_to_evaluate` if either is unknown | | `unsupported_unit_conversion` (unsupported) |
| `unit_price_vs_po` | line | `po_line_link` pass, compatible unit, `unit_price`, invoice currency and PO currency both known and `USD` | `unable_to_evaluate` | | `price_mismatch` |
| `receipt_coverage` | shared PO line | §12 | Per §12.4 order | | `receipt_coverage_shortfall` |
| `po_quantity_ceiling` | shared PO line | §12 | Per §12.4 order | | `po_quantity_exceeded` |

Repeated PO-line mappings within one invoice raise `unsupported_repeated_po_line_mapping` (unsupported structure). Their effect on demand is defined in §12.3.

**Currency comparability.** Monetary comparisons across documents (unit price vs PO, price variance) require both currencies to be known and `USD`. A PO with an unsupported currency is preserved with an `unsupported_currency` issue on the reference record. Its price comparisons and price metrics are `unable_to_evaluate`, and it is never treated as USD. A blank or malformed PO currency makes the PO line unusable (S field, §6.3). Quantity checks and invoice-internal arithmetic do not depend on currency.

### 10.3 Required-field gate

Auto-clearance requires all of the following:

- a confirmed supplier and PO link;
- known `invoice_number`, `invoice_date`, `currency`, `tax`, `shipping`, `discount`, and `invoice_total`;
- for every line, `line_number`, a confirmed PO-line link, `item_code`, `quantity`, `unit`, `unit_price`, and `line_amount`.

A missing gate field makes `required_fields` `unable_to_evaluate` and blocks auto-clear, even when no other check uses the field (for example `invoice_date`).

## 11. Arithmetic, rounding, and discrepancy metrics

### 11.1 Rules

- Exact decimal arithmetic throughout; binary floats are never used.
- Unit price and quantity are compared exactly (zero tolerance).
- Per line: `expected_line_amount = ROUND_HALF_UP(quantity × unit_price, 2)`. Each line is rounded and validated separately.
- `expected_invoice_total = Σ stated line_amount + tax + shipping − discount`. A matching total never cancels a line error.
- Inputs are never rounded (§5.2).

### 11.2 Worked fixtures (exact recomputation)

| ID | Inputs | Exact product | Expected | Stated | Result |
| --- | --- | --- | --- | --- | --- |
| F1a | 3 × 33.3333 | 99.9999 | 100.00 | 100.00 | `line_arithmetic` pass |
| F1b | 3 × 33.3333 | 99.9999 | 100.00 | 99.99 | fail by 0.01 |
| F2 | 2.5 × 0.0500 | 0.12500 | 0.13 | 0.13 | pass |
| F3 | Two lines of 2.5 × 0.0500 | 0.12500 each | 0.13 + 0.13; total 0.26 | 0.13, 0.13; 0.26 | pass; rounding the invoice once would give 0.25 |
| F4 | L1 10 × 20.0000; L2 5 × 10.0000 | 200.0000; 50.0000 | 200.00; 50.00; total from stated 250.00 | 210.00; 40.00; total 250.00 | L1 fail (+10.00), L2 fail (−10.00), total pass |
| F5a | Quantity `40.000` | — | Valid 40 | — | No issue |
| F5b | Quantity `40.0001` | — | — | — | `excess_precision`; quantity unknown |
| F5c | Unit price `33.33335` | — | — | — | `excess_precision`; price unknown |
| Z7 | 0.001 × 1.0000 | 0.0010000 | 0.00 | 0.00 | pass (0.01 would fail) |
| Z1 | 100.0000 vs PO 100.0000 | — | — | — | `unit_price_vs_po` pass |
| Z2 | 100.0001 vs PO 100.0000 | — | — | — | fail |

### 11.3 Discrepancy metrics

- Metrics are computed from exact values and rounded only for display. Labels record both `exact` and `display` values.
- Metrics never decide check eligibility. Price metrics are produced only when both currencies are comparable (§10.2).
- Independently rounded exposures are not summed without a defined aggregation policy.

| Scenario | Inputs | Metrics |
| --- | --- | --- |
| B02 | 40 × 105.0000 vs PO 100.0000 | Invoice value 4200.00; price variance 200.00 |
| B05 | 60 × 60.0000; 50 received | Invoice value 3600.00; unsupported quantity value 600.00 |
| B12 | 60 × 105.0000 vs PO 100.0000; 50 received | Price variance 300.00 and unsupported quantity value 1050.00. They overlap on 10 units and are never added. |

## 12. Receipt coverage and PO quantity ceiling

### 12.1 Receipt eligibility

A receipt line counts toward a PO line only when it:

- is in the frozen snapshot;
- matches supplier, PO, PO line, item, and unit;
- has a positive quantity;
- passes relationship validation (§7.3).

Each receipt line key counts once (§7.2). Receipt and invoice dates are not compared (L4).

### 12.2 Coverage is a comparison, not an allocation

- `receipt_coverage` compares aggregate demand on a PO line with its eligible receipts.
- `po_quantity_ceiling` compares the same demand with `ordered_quantity`.

Neither check allocates, reserves, or prioritizes. No FIFO, date, or ID ordering applies. When demand exceeds the limit, every participating case requires review. A shortfall is a single PO-line metric; it is never presented as each case's exposure. A human resolution neither reserves receipts nor removes demand.

### 12.3 Demand

- **Participating lines** are active, non-rejected invoice lines in the frozen registry.
- **Confirmed demand** is the sum of validated, positive quantities, in a unit compatible with the PO line, of lines with a confirmed link to the PO line.
- **Potential demand** is an upper bound:
  - each unconfirmed line counts once on every PO line in its trustworthy candidate set;
  - lines in a repeated mapping are excluded from confirmed demand, and their summed validated quantity counts once as potential demand.
- Potential demand uses the same validated, positive, unit-compatible quantities. It is not an allocation and is not summed across PO lines.
- A line is **unbounded** if its quantity is unknown, its unit is incompatible or unknown, or it has no trustworthy candidate set. An unbounded line's quantity never enters the confirmed or potential sum.
- The **limit** (eligible received quantity, or `ordered_quantity`) is **trustworthy** only when its contributing records are valid, free of unresolved key or relationship conflicts on that PO line, and expressed in the PO line's unit.

### 12.4 Evaluation order (per PO line and check)

0. The limit is not trustworthy: **unable_to_evaluate**.
1. Confirmed demand exceeds the trustworthy limit: **fail** (proven).
2. Any unbounded line affects this PO line (§12.6): **unable_to_evaluate**.
3. Confirmed plus potential demand is within the limit: **pass**.
4. Otherwise: **unable_to_evaluate**.

Boundaries are exact. Demand 50 against 50 received passes, and 50.001 fails. Demand 60 against 60 ordered passes, and 60.001 fails. A receipt-key conflict on the PO line (DC35) makes the receipt limit untrustworthy, so coverage is `unable_to_evaluate` rather than a proven failure.

### 12.5 Candidate completeness

A candidate set is trustworthy only under these fixture assumptions:

- **C1.** The snapshot contains all relevant PO lines.
- **C2.** Item codes are canonical, with no aliases or substitutions.
- **C3.** Only verified identity fields exclude candidates: a confirmed supplier, a confirmed PO, and an item code that is either supplied in structured CSV (fixture-canonical) or confirmed by an exact PO-line link.

AI confidence, fuzzy similarity, supplier names, remit-to addresses, and unverified extracted item codes never narrow a set. A missing PO alone does not establish an empty set.

| Verified information | Trustworthy candidate set |
| --- | --- |
| Confirmed PO line | That PO line |
| Confirmed PO and verified item | Lines of that PO with that item |
| Confirmed supplier and verified item, PO unknown | That supplier's PO lines with that item; may be empty |
| Confirmed supplier, item unverified or unknown | All of that supplier's PO lines |
| Supplier unconfirmed | None (batch scope) |

A **trustworthy empty set** keeps the unmatched case in `awaiting_review` and blocks no PO line. Expected candidate sets exist only in labels and are never given to runtime matching (C4).

### 12.6 Scoped uncertainty

An unbounded line makes coverage and PO ceiling `unable_to_evaluate` on every PO line in its trustworthy candidate set. If no trustworthy set exists, the scope is every PO line in the batch. The line's own case stays `awaiting_review`. A missing candidate is never zero demand. Proven failures (step 1) still win.

### 12.7 Worked examples

PO line PO-1045/L1. INV-2402 is confirmed for 40 units. INV-2401 is an unconfirmed candidate for 30 units.

| Example | Received / ordered | Evaluation | INV-2402 coverage |
| --- | --- | --- | --- |
| R2-a | 100 received | 40 + 30 ≤ 100 | pass |
| R2-b | 50 received | 40 ≤ 50 < 70 | `unable_to_evaluate` |
| R2-c | 35 received | 40 > 35 | fail (proven) |
| R2-d1 | 100 received; INV-2403 from the same confirmed supplier has no PO, no item code, and an unknown quantity | Unbounded line; candidate set is all of the supplier's PO lines (§12.5) | `unable_to_evaluate` |
| R2-d2 | 100 received; INV-2403's supplier is unconfirmed | Batch scope | `unable_to_evaluate` |
| C01 | Receipt lines of 30 + 20 received; one invoice for 50 | 50 ≤ 50 | pass |
| C02 | 50 received; two confirmed invoices of 40 each | 80 > 50 | fail for both; one 30-unit PO-line shortfall |
| R5-X | 80 received, 60 ordered; two confirmed invoices of 40 each | Coverage 80 ≤ 80; ceiling 80 > 60 | Coverage pass, ceiling fail, for both |

Repeated mapping: INV-2501 lines of 20 and 20 both map to PO-1045/L1, and INV-2502 is confirmed.

| Example | Received | INV-2502 confirmed | Evaluation | INV-2502 coverage |
| --- | --- | --- | --- | --- |
| D4-a | 60 | 15 | 15 + 40 ≤ 60 | pass |
| D4-b | 50 | 15 | 15 ≤ 50 < 55 | `unable_to_evaluate` |
| D4-c | 50 | 55 | 55 > 50 | fail |

In every variant INV-2501 is `awaiting_review` and its own coverage is `unable_to_evaluate`. Ordered quantities in these examples are set high enough that the ceiling does not interfere.

## 13. Duplicate candidates

- **Candidate rule:** two invoice records are duplicate candidates when their **confirmed supplier and exact, case-sensitive `invoice_number`** match, evaluated across the complete declared registry. Rejected records are included as candidates for detection.
- Differences in amount or PO do not prevent detection; they are shown as compared values. There is no automatic rejection. There is no fuzzy matching (L3).

**Uncertainty scope:**

| Registry record has | Affected cases |
| --- | --- |
| Confirmed supplier, unknown `invoice_number` | Cases of the same supplier |
| Unknown supplier, known `invoice_number` | Cases with the same `invoice_number` |
| Both unknown | The batch |

Affected cases receive `unable_to_evaluate`. A case with an already detected candidate keeps `possible_duplicate`.

**Detection and disposition:**

- Detection history is preserved.
- A human disposition is recorded as an issue resolution with decision provenance, never as an algorithmic pass.
- While the resolution stays applicable, a rejected candidate does not create a new unresolved issue on every rerun. Stable issue identity is pending (M6).
- If `duplicate_detection` is `unable_to_evaluate` for a case because of the uncertainty scope above, an existing duplicate resolution cannot support closure. The case stays `awaiting_review` and the resolution stays in history. If the uncertainty later clears and the candidate set is unchanged, the resolution applies again. A new candidate requires renewed review (§14.3).

## 14. Decisions, states, and outcomes

### 14.1 Scoped decisions

- Decisions apply to individual cases. A multi-case retain/reject action is outside core scope.
- Each decision records actor, authorization, rationale, inspectable evidence references, and the expected case version.
- Decision, outcome, and history persist atomically.

These are requirements for story 040. They are pending (R1) and not implemented.

### 14.2 Rejection

An authorized rejection is permitted while analysis is pending, failed, or stale, provided:

- the expected case version is current;
- the reviewer is authorized;
- a rationale and evidence references are present.

Late results cannot reopen or overwrite `rejected`, and rejection does not imply that analysis succeeded.

A rejection creates a new snapshot and request for affected coverage checks, leaving earlier snapshots immutable (M3). Rejected records remain auditable and are excluded from active demand, but stay in duplicate detection (§13). Rejection alone never resolves a retained case.

### 14.3 Resolution applicability

- A resolution applies only to its scoped issue.
- A new duplicate candidate or materially changed evidence invalidates it for closure; it is kept in history and renewed review is required.
- Uncertain duplicate detection also prevents closure by an existing resolution (§13).
- Resolving price leaves quantity open.

### 14.4 State dimensions (architecture §7)

| Dimension | Values |
| --- | --- |
| Processing | `not_started`, `queued`, `running`, `completed`, `failed` |
| Analysis freshness | current, stale |
| Business outcome | `pending`, `awaiting_review`, `auto_cleared`, `human_resolved`, `rejected` |

| Situation | Processing | Freshness | Business outcome |
| --- | --- | --- | --- |
| New case, not analyzed | `not_started` / `queued` | — | `pending` |
| First run failed | `failed` (visible) | — | `pending` |
| Accepted current run | `completed` | current | Derived (§14.5) |
| Inputs or context changed after an outcome | `queued` / `running` | stale | Prior outcome shown as history only; not closable |
| Rerun failed after a change | `failed` | stale | Prior outcome shown as history only |
| Unchanged rerun queued or running | `queued` / `running` | Stays current | Accepted outcome remains; closure eligibility unchanged |
| Unchanged rerun failed | `failed` (visible) | Stays current | Accepted outcome remains; closure eligibility unchanged |
| Authorized rejection at any point | Unchanged | Unchanged | `rejected` |

Clearance and closure require an accepted, current analysis. Queued, running, or failed processing never itself clears or closes a case, and never by itself sets `awaiting_review`. Only changed inputs or context make an accepted analysis stale. A rerun with unchanged inputs and context that is queued, running, or failed leaves the accepted analysis current, so the outcome and closure eligibility derived from it are unchanged, and the processing state stays visible. A historical clearance is never displayed as current.

While analysis is stale, the required behavior is that the prior outcome is treated and shown only as history and cannot close the case. Which outcome value the API reports as current during that period is pending (M7, with 039 and 041). So are the final enum names. Check execution state `pending` (§10.1) and business outcome `pending` are different dimensions that share a word; M7 should keep them distinguishable.

### 14.5 Outcome derivation

Apply in order:

1. **`rejected`** if an authorized rejection is recorded on this case. This takes precedence regardless of processing or freshness.
2. **`pending`** if the case has never had an accepted analysis. Queued, running, or failed processing leaves it `pending` and does not make it `awaiting_review`.
3. If inputs or context changed after the last accepted analysis (stale) and no newer analysis is accepted, whether it is queued, running, or failed, the case cannot be closed. The prior outcome is history only, and its current representation is pending (M7, §14.4).
4. With an accepted, current analysis, including while an unchanged rerun is queued, running, or failed:

| Outcome | Condition |
| --- | --- |
| `auto_cleared` | Every applicable required check passes without relying on any exception resolution, the gate passes, and no input or unsupported issue is open |
| `human_resolved` | At least one applicable explicit business-exception resolution exists, every other required check passes, the gate passes, and no input or unsupported issue is open |
| `awaiting_review` | Any other result of an accepted, current analysis |

A validated correction or confirmed link alone never produces `human_resolved` (§14.6).

Input-validation and unsupported issues cannot be closed by an exception resolution. They clear only through a validated correction that creates a new input revision, or the case ends in an authorized rejection. For example, a case with currency `EUR` or a negative line amount stays `awaiting_review` until it is corrected or rejected.

### 14.6 Corrections and confirmed links

A validated correction or reviewer-confirmed link, followed by a current accepted run in which every applicable required check passes, yields `auto_cleared`. Human-assisted input and matching provenance is preserved. This is not an exception override.

**A1 review procedure** (fixture assumption): the supplier master is the trusted synthetic reference. A remit-to address on the invoice that matches exactly one candidate's master address is sufficient corroboration. The reviewer records the evidence references used. Neither the reviewer nor runtime obtains the identity from labels.

In automated runs, scripted reviewer steps come from the action-step plan. The requirement is that each scripted decision cites inspectable evidence that supports it on its own, and that runtime components never read the plan or the labels.

## 15. Exception combinations

| Combination | Expected labels | Case outcome | Manifest |
| --- | --- | --- | --- |
| Price + quantity (B12) | `price_mismatch` on the line; coverage fail on the PO line; metrics separate | `awaiting_review`; resolving price leaves quantity open | DC10, AS04 |
| Missing PO + dependent checks (B06) | `po_link` and PO-dependent checks unable; arithmetic still evaluated | `awaiting_review` | DC14 |
| Line arithmetic + missing PO | Line fail preserved; PO checks unable | `awaiting_review` | DC36, AT07 |
| Passing line + failing line (D3) | Exception on line 2 only | `awaiting_review` | DC13 |
| Total pass + offsetting line failures (F4) | Two line fails; total pass | `awaiting_review` | DC50 |
| Possible duplicate + shared coverage (B11) | `possible_duplicate` on both; coverage fail on the shared PO line | Both `awaiting_review` | DC08–DC09 |
| Contending invoices (C02) | Coverage fail; one PO-line shortfall | Both `awaiting_review` | DC11–DC12 |
| Coverage pass + ceiling fail (R5-X) | Two checks with separate labels | Both `awaiting_review` | DC33–DC34 |
| Repeated mapping + other cases (D4) | Unsupported structure; potential demand | Other cases per §12.7 | DC27–DC32 |
| Unit mismatch + dependents | `unsupported_unit_conversion`; price and coverage unable | `awaiting_review` | DC62 |
| Supplier pricing email + price mismatch (B03) | Price fail; email cited as context; no amendment | `awaiting_review` | DC04 |
| Missing gate field + otherwise clean | Gate unable | `awaiting_review` | DC65 |

Multiple-blocker adversarial combinations, conflicting or injected emails, ambiguous identity groups, and similar-but-ineligible groups belong to story 020.

## 16. Expected label schema

Labels are evaluation-only (§19.4). Field names are fixture vocabulary, not API names (M7).

| Label group | Contents |
| --- | --- |
| Identity | Plan entry ID; family; batch; split; path; layout; dataset version |
| Expected fields | Per field: expected value (`exact`), `unknown`, or classification; expected provenance targets or `absent` |
| Expected links | Supplier, PO, and PO-line links with expected confirmation basis; expected candidate sets |
| Expected checks | Per scoped key (§19.3): execution state, result, reason code, compared values (`exact` and `display`), required citation targets |
| Expected issues | Category (business exception, input/structure, unsupported), code, line ID or null |
| Expected outcomes | Business outcome at `initial` and after each action step; processing and freshness for the step |
| Action steps | Actor and role, action, evidence references, expected input revision and snapshot version, expected resulting state |

**Required citation targets:**

- Price claims cite the invoice line and the PO line.
- Quantity coverage claims cite the invoice line and each contributing receipt line.
- Pricing-notice context cites the email body span.
- Arithmetic claims cite the stated amounts.

## 17. Open dependencies

### 17.1 Interface alignment (pending; no agreement recorded)

Each row states the behavior the contract needs. The mechanism, schema, and naming are left to the owning story.

| ID | Required behavior | Owner story | Left to the owner |
| --- | --- | --- | --- |
| M1 | Quantity (3 dp), unit price (4 dp), and money (2 dp) are stored and exchanged exactly, without float conversion or rounding | 005 | Total precision, range, column types |
| M2 | Source IDs stay distinct from application IDs. Logical keys (§7) remain resolvable. Conflicting occurrences of one key can be preserved for review | 005, 008 | ID formats and lengths, text lengths, whether any logical key becomes a constraint |
| M3 | Each analysis can be reproduced from an immutable record of what it used: eligible receipts, the invoice registry including rejection state, and candidate links with confirmation state. Later changes create a new record | 005 | Table design, snapshot granularity |
| M4 | `item_code` is retained on PO lines and invoice lines | 005 | Column placement |
| M5 | No runtime role can read labels, manifests, or seeds. Held-out material can be frozen separately | 006, 019 | Storage location, role model |
| M6 | A resolution stays attached to the same issue across reruns while its scope is unchanged | 005 | Issue key design |
| M7 | APIs distinguish check result, check execution, processing, freshness, outcome, and issue category. Decimals cross HTTP as strings | 008 | Enum names, field names, versioning |
| M8 | Provenance retains source location (CSV record and column, PDF page, EML header or offsets) with raw text, plus normalized citation text where cited. Bounding boxes are optional | 005 | Storage shape |
| M9 | Retrying one ingestion creates no new record. Distinct ingestions of identical bytes stay distinct records | 005, 022, 027 | Idempotency mechanism |
| R1 | Per-case decisions carry actor, authorization, rationale, evidence, and expected version. Authorized rejection works while analysis is pending, failed, or stale. Late results cannot overwrite decisions | 040 | Authority model, API shape |

### 17.2 Layout and adapter items

| ID | Item | Owner |
| --- | --- | --- |
| O1 | Whether TXT is a supported email layout | 024 |
| O3 | CSV and EML adapter contracts based on §6–§8 | 024 |

### 17.3 Service-owned mechanisms (not fixture-covered; not implemented)

| Mechanism | Owning stories |
| --- | --- |
| Stale-result rejection; late results cannot overwrite decisions | 038, 039, 041 |
| Decision concurrency, expected version, idempotency | 040 |
| Persistence and recovery | 039, 045, 063 |
| Runtime and role isolation from labels | 006, 019 |
| Model unavailable and explanation fallback (C10) | Service verification for 049/050 |
| Conflicting or injected email (C11) | 020 and extraction/explanation tests |

## 18. Relationship to the business-scenario draft

For fixture v0.1, this contract supersedes the following draft content. The draft keeps its example role.

| Draft content | Superseded by |
| --- | --- |
| Proposed fixture conventions: currency and units | §3 |
| Price/quantity tolerance | §3, §11 (zero tolerance for fixtures only) |
| Arithmetic | §11 |
| Receipts | §12 |
| Section D, minimum fixture and ground-truth contract | §6–§9, §16, and the manifest |
| B08 extraction-correction mechanics | Injected recovery test (manifest DC16) |
| B11 duplicate criteria | §13 candidate rule; B11 remains a valid example |
| C13 tolerance-boundary sign-off blocker | §11 and §12.4 boundaries for fixtures |

Not superseded, still open product-wide:

- Price-amendment authority (B04 is deferred from v0.1).
- The UI waiting-status label.
- Tolerances beyond fixtures.
- Review authority beyond the A3 fixture assumption.

## 19. Split boundaries

### 19.1 Families

Families are connected components over:

- shared evidence or reference context (PO line, receipts);
- duplicate candidacy;
- a pricing event (supplier, item, price change);
- an action sequence;
- CSV/PDF variant pairing;
- near-identical supplier sets.

Components are computed before split assignment and are never divided to meet a target ratio. Splits use disjoint supplier pools and non-overlapping PO, receipt, and invoice numbers. No identifier, filename, or content encodes the scenario, family, split, or expected result.

### 19.2 Batches

Each batch belongs to one split. Labels are defined for the declared batch composition. Fixtures whose uncertainty can block other cases (unknown supplier, no trustworthy candidates) are isolated so that unintended cross-case blocking does not change other expected results.

### 19.3 Metric keys

| Scope | Key |
| --- | --- |
| Invoice-level check | `(execution, path, case, check, line = null)` |
| Line-level check | `(execution, path, case, line, check)` |
| Shared PO-line check | `(execution, path, snapshot, po_line_key, check)` |
| Participation | `(execution, path, snapshot, po_line_key, case, line, demand_class)` |
| Case exception and outcome | `(execution, path, case, stage)` with `stage` = `initial` or an action step |

Per-case requests reference shared PO-line results; they do not multiply them.

### 19.4 Isolation and independence

- **Runtime isolation:** services and models never access labels, expected values, expected candidate sets, expected provenance, family or split metadata, manifests, or seeds. Runtime-derived candidate sets and provenance are normal runtime outputs. They do receive normal operational metadata (§9). Controlled-extractor outputs used by recovery and contract fixtures are declared test inputs for that path. They contain only the extracted field values and locations a real extractor would return, and never expected links, candidate sets, check results, or outcomes.
- **Evaluation independence:** held-out fixtures, values, labels, seeds, and evaluation settings are frozen before evaluation and kept out of development and tuning. Folder separation alone is not isolation. If held-out data informs debugging or tuning, that use is recorded, the cohort is retired to development, and a fresh version is used for the next independent evaluation.
- **Public documentation:** documents scenario types, structure, and aggregate counts only. Held-out values, inputs, answer labels, and the mapping from sealed case IDs to plan entries are not published here.

The storage boundary is pending (M5).

## 20. Change log

| Version | Date | Change |
| --- | --- | --- |
| v0.1 draft | 2026-10-28 | Initial contract from the xSyncrAI-016 exploration; interface alignment pending |
