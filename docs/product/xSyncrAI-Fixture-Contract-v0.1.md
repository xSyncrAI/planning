# xSyncrAI Synthetic Fixture Contract v0.1

Procure-to-pay Business Pack · Story [xSyncrAI-016](../../tasks/xSyncrAI-016.md) · v0.1, reviewed November 2, 2026 (documentation deliverable); storage alignment with 005/006, owner decisions, and acceptance of the 008 HTTP foundation 2.0.0 recorded (§17.4–§17.6)

## 1. Status and authority

This contract defines the synthetic fixture inputs, expected labels, and evaluation boundaries for fixture version v0.1. Its requirements are specified in the OpenSpec change [`define-synthetic-fixture-contract`](../../openspec/changes/archive/2026-11-02-define-synthetic-fixture-contract/proposal.md), and its rationale and rejected alternatives are in the [design](../../openspec/changes/archive/2026-11-02-define-synthetic-fixture-contract/design.md). The case inventory is in the [fixture manifest](xSyncrAI-Fixture-Manifest-v0.1.md).

- **Fixture contract, not product policy.** Rules marked *fixture assumption* apply to v0.1 fixtures only. They do not settle product-wide tolerances, amendment authority, review authority, or input support.
- **Logical, not physical.** This contract defines logical types, keys, and semantics. Supported capacities for numbers, identifiers, keys, text, and line numbers are adopted from the 005/006 schema as fixture and adapter limits (§5.5). API names and representations follow the story 008 business foundation 2.0.0, which the story owner accepted on 2026-11-02 (§17.6). §17.4 records what the delivered schema supports. Schema support is not owner sign-off, and no agreement with the owning stories is implied.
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

Capacities are supported fixture and adapter limits (§5.5). Lengths count characters (Unicode code points).

| Type | Definition |
| --- | --- |
| `id` | Business identifier: 1–256 characters; exact, case-sensitive comparison; characters `A–Z a–z 0–9 - _ / .`; leading or trailing whitespace is malformed, never trimmed. Matches the reviewed domain `app.source_id`. |
| `key` | Raw source or harness key: 1–256 characters of any Unicode text except U+0000 (NUL), matching the 008 `OpaqueKey` representation (§17.6); compared exactly; never trimmed, normalized, or case-folded. The `id` character set is **not** applied (§7.6). |
| `int+` | Integer from 1 to 2,147,483,647. Zero or negative values fail this positive-integer rule (§5.4). |
| `qty` | Decimal, at most 3 meaningful decimal places; absolute value below 10^12 (§5.5) |
| `price` | Decimal, at most 4 meaningful decimal places; absolute value below 10^12 (§5.5) |
| `money` | Decimal, at most 2 meaningful decimal places, USD; absolute value below 10^16 (§5.5) |
| `date` | `YYYY-MM-DD`, a valid calendar date |
| `currency` | ISO 4217 code; only `USD` is supported in v0.1 |
| `unit` | `EA` or `BOX` |
| `text` | UTF-8 free text, at most 4,096 characters. Every §6 `text` field maps to the reviewed typed-text domain `app.short_text`. Raw source text, citation text, EML headers, and EML bodies are not `text` fields; they are bounded only by intake file limits. |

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

**Value equality and wire form.** Equality is by exact decimal value. `40`, `40.000`, and `40.0000` are the same quantity, and `-0` or `-0.00` is zero, not a negative value. Over HTTP the 008 decimal components emit the canonical form, so source `40.0000` crosses as `"40"` and zero as `"0"`. The original source text is preserved separately as cited raw text (§9). Expected `exact` values are compared by value, never as strings or floats. Display text, such as a two-decimal currency rendering, is presentation and need not equal the wire string (§16, §17.6).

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
| Malformed | Fails §5.1; invalid date; `id` outside its character set or whitespace-padded; `key` containing U+0000; `int+` that is not an integer or is zero or negative | unknown; raw preserved | input validation / `malformed_value` | Dependent checks `unable_to_evaluate`; blocks auto-clear |
| Excess precision | Valid lexical form, meaningful digits beyond scale | unknown; raw preserved | input validation / `excess_precision` | Same as malformed |
| Out of capacity | Exceeds a supported capacity (§5.5): numeric magnitude, `id`/`key`/`text` length, or `int+` above 2,147,483,647 | unknown; raw preserved | input validation / `out_of_range` | Same as malformed |
| Unsupported | Valid form, scale, and capacity; outside v0.1 domain | Value preserved | unsupported input / code per §5.3 | Dependent checks `unable_to_evaluate`; blocks auto-clear |

**Overlapping violations.** Every applicable finding is recorded; none hides another. The field takes the first applicable class in the order malformed, excess precision, out of capacity, unsupported, and that class decides whether the value is known. Findings that cannot be evaluated are not invented: a malformed number has no parsed value, so it records `malformed_value` only. A value with valid syntax is checked for scale, capacity, and domain separately. For example, `-10000000000000000.00` as `line_amount` records `out_of_range` and `unsupported_negative_amount`; the field is out of capacity and its value is unknown. An `id` of 300 characters containing a space records `malformed_value` and `out_of_range`.

An absent field is never a precision failure. A missing tax, shipping, or discount is unknown, never zero. No v0.1 layout defines omission as zero.

**Examples:**

| Raw | Class |
| --- | --- |
| `1,000`, `$5`, `1e3`, `.5`, `007` | Malformed |
| `-50.00` as `line_amount` | Unsupported credit note |
| `EUR` as `currency` | Unsupported currency |
| Blank `tax` | Missing; tax unknown |
| `1000000000000` as `quantity` | Out of capacity; quantity unknown |
| `0` as `line_number` | Malformed (positive-integer rule) |
| `2147483648` as `po_line_number` | Out of capacity |

### 5.5 Supported capacities

These capacities were adopted for fixture v0.1 by the story owner on 2026-10-29. They are **supported fixture and adapter limits, not new constraints on raw evidence storage.** An offending value keeps its raw text and provenance and is classified as `out_of_range` (§5.4). It is never truncated, rounded, clamped, or coerced into a typed value.

| Fields | Capacity | Storage basis (005/006) |
| --- | --- | --- |
| Business identifiers (`id`: `invoice_number`, `supplier_id`, `po_number`, `item_code`, `receipt_id`) | 1–256 characters, `id` character set | Domain `app.source_id` |
| `source_invoice_record_id` (`key`) | 1–256 characters; no character set; U+0000 excluded | Raw `text` in `app.source_records.source_record_id` |
| Occurrence key (`key`, §7.5) | 1–256 characters; no character set; U+0000 excluded | Raw `text` in `app.ingestion_occurrences.idempotency_key` |
| `document_key` (`key`, §7.5) | 1–256 characters; no character set; U+0000 excluded | Fixture-side only; no storage column (the harness maps it to the document UUID) |
| `text` fields (§6) | At most 4,096 characters | Domain `app.short_text` |
| `line_number`, `po_line_number`, `receipt_line_id` | 1 to 2,147,483,647 | PostgreSQL `integer` columns; positivity is this contract's rule (§4) |

Numeric capacities come from the domains `app.qty`, `app.price`, and `app.amount` (migration `app_0001`, parity-tested against the 005 reference SQL):

| Type | Scale | Absolute value, exclusive bound | Largest stored magnitude |
| --- | --- | --- | --- |
| `qty` | 3 | 10^12 | `999999999999.999` |
| `price` | 4 | 10^12 | `999999999999.9999` |
| `money` | 2 | 10^16 | `9999999999999999.99` |

- Capacities are **not business limits**. The field-specific domains in §5.3 still decide what is supported:
  - quantities and unit prices must be greater than 0, so zero or negative values that fit are preserved and classified `unsupported_input`;
  - stated money fields (`line_amount`, `tax`, `shipping`, `discount`, `invoice_total`) may be zero, as in DC54's `0.00` line amount and valid zero tax, shipping, or discount;
  - negative money that fits is preserved and classified `unsupported_negative_amount`.
- Excess-precision raw text is preserved in the same way as out-of-capacity text (§5.4).
- Derived values (products, expected line amounts, variances, demand sums) are not limited by these capacities. They are computed exactly (§11) with enough decimal precision for the largest products; sizing the arithmetic context belongs to story 048.
- Decimals cross HTTP as exact strings in the 008 `Quantity`, `UnitPrice`, `StatedAmount`, and `DerivedDecimal` components. The wire form is canonical and is compared by value (§5.2, §17.6).

### 5.6 Planned capacity-boundary verification

This is **planned contract verification, not executed tests**: no adapter, generator, or harness exists. The rows are not invoice cases and are not in the manifest inventory. Executable fixture coverage remains downstream, with adapters (024), the generator (017), and rules (048). Every out-of-capacity row also requires that the raw text and its provenance are preserved, and that the value is never truncated, rounded, or coerced.

| ID | Field | Raw input | Expected classification | Expected value |
| --- | --- | --- | --- | --- |
| CB01 | `quantity` | `999999999999.999` | Present (largest supported) | `999999999999.999` |
| CB02 | `quantity` | `1000000000000` (exact bound) | `out_of_range` | Unknown; raw preserved |
| CB03 | `quantity` | `999999999999.9991` | `excess_precision` only (not rounded into capacity) | Unknown; raw preserved |
| CB04 | `quantity` | `-999999999999.999` | Unsupported (`unsupported_input`, not greater than 0) | Value preserved; never a valid business value |
| CB05 | `unit_price` | `999999999999.9999` | Present (largest supported) | `999999999999.9999` |
| CB06 | `unit_price` | `1000000000000.0000` (exact bound) | `out_of_range`; redundant zeros do not change magnitude | Unknown; raw preserved |
| CB07 | `line_amount` | `9999999999999999.99` | Present (largest supported) | `9999999999999999.99` |
| CB08 | `invoice_total` | `10000000000000000.00` (exact bound) | `out_of_range` | Unknown; raw preserved |
| CB09 | `line_amount` | `-10000000000000000.00` | `out_of_range` and `unsupported_negative_amount`; class out of capacity | Unknown; raw preserved |
| CB10 | `invoice_number` | 256 characters from the `id` set | Present (largest supported) | Exact 256-character value |
| CB11 | `invoice_number` | 257 characters from the `id` set | `out_of_range` | Unknown; all 257 characters preserved, never cut to 256 |
| CB12 | `source_invoice_record_id` | 256 characters including a space and `#` | Present (no character set for `key`) | Exact value; groups rows (§7.1) |
| CB13 | `source_invoice_record_id` | 256 two-byte characters such as `é` (512 bytes) | Present (length counts characters, not bytes) | Exact value |
| CB14 | `source_invoice_record_id` | 257 characters | `out_of_range`; structural field, so the rows form no usable invoice record | Rows and raw text preserved with findings |
| CB15 | `supplier_name` (invoice) | 4,096 characters | Present (largest supported) | Exact value |
| CB16 | `supplier_name` (invoice) | 4,097 characters | `out_of_range`; open input issue blocks auto-clear | Unknown; raw preserved |
| CB17 | EML body | 10,000 characters | No capacity finding (raw evidence) | Body preserved |
| CB18 | `line_number` | `1` | Present (smallest supported) | `1` |
| CB19 | `line_number` | `2147483647` | Present (largest supported) | `2147483647` |
| CB20 | `po_line_number` | `2147483648` (exact bound plus one) | `out_of_range` | Unknown; raw preserved |
| CB21 | `receipt_line_id` | `0` | `malformed_value` (positive-integer rule); structural field, so the receipt line is unusable | Unknown; raw preserved |
| CB22 | `line_number` | `-1` | `malformed_value` (positive-integer rule) | Unknown; raw preserved |
| CB23 | `source_invoice_record_id` | 10 characters including U+0000 | `malformed_value` (`key` excludes NUL); structural field, so the rows form no usable invoice record | Unknown; the raw bytes stay in the stored document with the finding. How a row-level raw copy represents NUL is adapter work (024) |

Occurrence and document keys are harness-generated, stay within capacity, and never contain U+0000. A submission with an over-capacity or NUL-containing key is not a fixture input. Such a key fails the 008 `OpaqueKey` representation; the endpoint's refusal behavior belongs to 022 and 027.

## 6. Record schemas

Column conventions:

- **Level** is header (H) or line (L).
- **S** (structural): if blank, malformed, excess-precision, or out of capacity, the record or line is unusable and a validation issue is recorded.
- **Gate**: required for auto-clearance (§10.3).
- **Blank** means unknown unless the field is S.

### 6.1 Invoice (CSV columns in this order)

| Column | Level | Type | S | Gate | Notes |
| --- | --- | --- | --- | --- | --- |
| `source_invoice_record_id` | H | `key` | ✓ | — | Groups rows within one document (§7.1) |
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

- **Grouping key:** document identity plus `source_invoice_record_id`. Rows are never grouped by `invoice_number`, and never across documents. This matches the delivered schema: `app.source_records` is unique per `(organization, document, source_record_id)`.
- Repeating a record ID across rows **within one document** groups those rows into one invoice; it does not create another invoice.
- The same record ID in **different documents** creates separate invoice records. They may be duplicate candidates under §13; both are preserved.
- Different record IDs may represent duplicate business invoices; both are preserved.
- Repeated header values must agree. A conflict is a `record_structure_conflict` issue, and no value is chosen silently.
- A repeated `line_number` within a record is a `repeated_line_number` issue. Lines are not double-counted, and no second record is created.
- Header amounts are counted once per invoice.

### 7.2 Reference keys

Supplier, PO-line, and receipt-line keys are **scoped logical identities** within a snapshot. They are not database constraints on raw intake: the 005/006 typed reference versions use surrogate UUIDs and have no uniqueness constraint on these keys, so conflicting rows are stored side by side.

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

Each fixture ingestion is an occurrence with its own `occurrence_key`, a `key` of 1–256 characters (§5.5). It is a harness key, not the application occurrence UUID that 008 calls `occurrence_id`. The harness generates occurrence keys as opaque values that encode no scenario, family, split, or expected result (§19.1). An occurrence may contain several documents. Each document has a `document_key`: an opaque, harness-generated `key` of 1–256 characters (fixture-only capacity approved by the story owner on 2026-10-29) that is unique within its occurrence and encodes no scenario, family, split, or expected result. The file name is metadata only, so two files with the same name in one occurrence keep different document keys. A content hash is never document identity, so byte-identical files also keep separate keys. The harness submits each occurrence idempotently, with `occurrence_key` as the 008 `idempotency_key` in the `owner-batch` scope of the runtime batch (§17.6). A retry with an equal payload therefore creates no new record, and a changed payload under the same key is refused with `idempotency_conflict`. Storage may deduplicate identical bytes, but occurrences, documents, and source records remain distinct.

Content hashes identify bytes, not business invoices or ingestions. Storage supports this: `app.ingestion_occurrences` is unique on `(organization, intake_scope, idempotency_key)` and keeps a payload fingerprint; documents are separate rows per occurrence, and content hashes are not unique. The HTTP retry identity, intake-scope naming, and payload equality follow the accepted 008 interface (§17.6); their runtime enforcement belongs to 022, 023, and 027.

### 7.6 Application identifiers

Three kinds of identifier stay separate:

- **Application identities** are UUIDs assigned by the application.
- **Source identifiers** come from the evidence or the harness.
- **Fixture plan IDs** (`DC`, `DF`, `DB`, `AS`, `AT`, `FC`, `H…`) exist only in the manifest and labels.

No kind substitutes for another, and runtime never receives plan IDs (§19.4). In the 005/006 schema, source identifiers are stored in separate text columns and are never primary or foreign keys. They fall into separate namespaces, which this contract does not treat as one domain:

| Source identifier | Type and capacity (§5.5) | Convention | Storage |
| --- | --- | --- | --- |
| Business identifiers: `invoice_number`, `supplier_id`, `po_number`, `item_code`, `receipt_id` | `id`, 1–256, `id` character set | Source values; no uniqueness | Domain `app.source_id` |
| `source_invoice_record_id` | `key`, 1–256, any characters except NUL | Unique within its document; harness-assigned for PDFs (§8.2) | Raw `text`, unique per document |
| `occurrence_key` | `key`, 1–256, any characters except NUL | Opaque, harness-generated (§7.5) | Raw `text` idempotency key, unique per organization and intake scope; the occurrence itself is a UUID |
| `document_key` | `key`, 1–256, any characters except NUL | Opaque, harness-generated, unique within its occurrence (§7.5); never the file name or content hash | No storage column; the harness maps it to the document UUID. The file name is stored separately as display metadata |

The harness records the application UUIDs returned for each occurrence and document, and evaluation translates runtime UUID references through that record. A returned document UUID is associated with its submitted file by position in the ordered file list, as release 2.0.0 guarantees (§17.6). Source-provided references stay raw text; link state and confirmation live in `app.evidence_links` (§7.4). Identifier and UUID exchange over HTTP follows the accepted 008 mapping in §17.6: occurrence and document keys are never copied into UUID fields, and plan IDs are never sent.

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
- Extraction targets are the invoice fields of §6.1 except `source_invoice_record_id`, which the harness assigns per document. Both layouts print `line_number` (P1 `Line`, P2 `No.`) as an extracted source value. A row position generated by an extractor is not a source line number and never substitutes for it. Descriptions and subtotals are display-only.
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

TXT is an allowed intake file type. For fixture v0.1, a TXT file yields an explicit `unsupported_layout` result and is never parsed evidence; the story owner approved this fixture rule on 2026-10-29. On November 8, 2026 the user approved EML-only saved emails for the initial product adapter in [story 024](../../tasks/xSyncrAI-024.md), so TXT is also unsupported for normalization in `structured-v1`. Admission/security checking remains independent. Implementation and acceptance are recorded in that task; this decision does not claim delivery or permanently exclude a future TXT adapter.

## 9. Provenance

Every reference carries `text_raw` (exact source text) and, where cited, `text_normalized` (NFC with whitespace collapsed, used only for citation matching).

| Source | Reference fields | Example |
| --- | --- | --- |
| CSV | `occurrence_key`, `document_key`, `record_number` (1-based CSV record count including the header record), `column`, `text_raw` | First data row quantity: `record_number` 2, `column` `quantity`, `text_raw` `40` |
| PDF | `occurrence_key`, `document_key`, `page` (1-based), `text_raw`; optional `bboxes` when the path produces them, as `[x0, y0, x1, y1]` in PDF points, origin at the top-left of the CropBox, y increasing downward | `Invoice No: INV-2001` gives target `text_raw` `INV-2001` on page 1; if a box is recorded, it surrounds `INV-2001` only |
| EML header | `occurrence_key`, `document_key`, `header`, `text_raw` | `Date`, `Tue, 22 Sep 2026 09:14:00 -0400` |
| EML body | `occurrence_key`, `document_key`, `char_start`, `char_end` (code points, 0-based, end exclusive) on the canonical body, plus `text_raw` | `$105.00` in the example body gives offsets 61–68 |
| Derived value | `snapshot_id`, `inputs` (source references), `rule_version` | Coverage cites each contributing receipt line and invoice line |

The canonical EML body is decoded according to `Content-Transfer-Encoding` and charset, with CRLF and lone CR converted to LF and no other normalization. The example body has no line breaks before the amount, so the offsets are unaffected by newline handling.

Expected-provenance rules:

- **Support requires the source text, not just the location.** A reference must carry the cited source text (`text_raw`, or the cell/header/span value). Evaluation verifies that this text supports the cited value or claim, for example that the cited span contains `105.00` for a claimed new price. Document, page, or record identity alone does not establish support.
- **Bounding boxes are optional localization diagnostics.** A runtime provenance reference is complete without them when it carries the location and supporting source text. Expected targets record boxes so that localization can be scored, separately from support, when a path produces boxes.
- **Targets cover the value only**, never its label. Where boxes are recorded, a value spanning several lines (for example a remit-to address) has one box per line. A label's location may be recorded for diagnostics but is not scored.
- **Negative fixtures:** an intentionally missing field has expected value `unknown` and expected provenance `absent`. Extracting a value for it counts as inventing a value.
- **Runtime boundary:** runtime receives operational metadata (occurrence and document identities, file locations, snapshot composition) and derives its own provenance. Expected provenance is a label (§19.4).

Source references carry both `occurrence_key` and `document_key`, because one occurrence may contain several documents (§7.5). Storage supports these shapes: `app.field_provenance` references the document by its application UUID, which evaluation translates through the harness record (§7.6, §17.4 M8). Over HTTP, the 008 `EvidenceReference` carries application occurrence and document UUIDs instead of these keys; §17.6 maps each fixture reference field to its wire field. Scoring is defined in the [manifest](xSyncrAI-Fixture-Manifest-v0.1.md) §11.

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

Storage uses these values in `app.check_results` and `app.po_line_check_results`, which require a result exactly when execution is `completed`. The 008 `CheckObservation` uses the same names, with `result` null unless execution is `completed` (§17.6).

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

These are requirements for story 040. Storage for them exists (§17.4 R1). For fixture v0.1 only, scripted decisions are made by a **synthetic authorized reviewer** (fixture assumption A3, approved by the story owner on 2026-10-29). Product-wide authority, applicability, and runtime enforcement remain story 040 and are not implemented.

### 14.2 Rejection

An authorized rejection is permitted while analysis is pending, failed, or stale, provided:

- the expected case version is current;
- the reviewer is authorized;
- a rationale and evidence references are present.

Late results cannot reopen or overwrite `rejected`, and rejection does not imply that analysis succeeded.

A rejection creates a new snapshot and request for affected coverage checks, leaving earlier snapshots immutable (M3). Under batch-context invalidation (§14.7) every other non-rejected case in the batch with an accepted analysis becomes stale until its own accepted rerun. Rejected records remain auditable and are excluded from active demand, but stay in duplicate detection (§13). Rejection alone never resolves a retained case.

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

| Situation | Processing | Freshness | Current business outcome | Last accepted outcome (history) | Closable |
| --- | --- | --- | --- | --- | --- |
| New case, not analyzed | `not_started` / `queued` | — | `pending` | none | No |
| First run failed | `failed` (visible) | — | `pending` | none | No |
| Accepted current run | `completed` | current | Derived (§14.5) | Same as current | Per §14.5 |
| Immediately after a change to the case's inputs or its batch context (§14.7) | Unchanged; reevaluation may not have started | stale | **none** (null) | Previous accepted outcome | No |
| Reevaluation pending after such a change | `queued` / `running` / `failed` (visible) | stale | **none** (null) | Previous accepted outcome | No |
| After an accepted rerun on the changed inputs and context | `completed` | current | Derived (§14.5) | The new accepted outcome | Per §14.5 |
| Unchanged rerun queued or running | `queued` / `running` | Stays current | Accepted outcome remains | Unchanged | Unchanged |
| Unchanged rerun failed | `failed` (visible) | Stays current | Accepted outcome remains | Unchanged | Unchanged |
| Authorized rejection at any point | Unchanged | Unchanged | `rejected` | Unchanged | Not applicable (`rejected` is final) |

Clearance and closure require an accepted, current analysis. Queued, running, or failed processing never itself clears or closes a case, and never by itself sets `awaiting_review`. Only changed inputs or context make an accepted analysis stale. A rerun with unchanged inputs and context that is queued, running, or failed leaves the accepted analysis current, so the outcome and closure eligibility derived from it are unchanged, and the processing state stays visible. A historical clearance is never displayed as current.

**Stale fixture semantics** (approved by the story owner, 2026-10-29):

- A stale case has **no effective current business outcome**. Labels record this as a null current outcome.
- The previous accepted outcome is kept as **history**.
- **Closure is blocked.**
- There is no business outcome value `stale`; staleness is the freshness dimension.
- A case that never had an accepted analysis is `pending`, not null, and never becomes stale.

Over HTTP, the accepted 008 `CaseState` uses the same representation: `analysis_freshness` `stale`, a null `current_outcome`, the preserved `last_accepted_outcome`, and `can_close` false (§17.6). Its enum names match this section. Check execution state `pending` (§10.1) and business outcome `pending` stay distinguishable because they are different fields (`CheckObservation.execution_state` and `CaseState.current_outcome`). Deriving these states at import and serving them remain 039 and 041 work.

### 14.5 Outcome derivation

Apply in order:

1. **`rejected`** if an authorized rejection is recorded on this case. This takes precedence regardless of processing or freshness.
2. **`pending`** if the case has never had an accepted analysis. Queued, running, or failed processing leaves it `pending` and does not make it `awaiting_review`.
3. **No current outcome (null)** if inputs or context changed after the last accepted analysis (stale) and no analysis on the changed inputs and context has been accepted yet, whether reevaluation has not started or is queued, running, or failed. The case cannot be closed, and the prior outcome is history only (§14.4).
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

### 14.7 Batch-context invalidation

This matches the delivered conservative invalidation (005 data model). The **shared batch context** is the frozen snapshot content: the invoice registry with each case's input revision and rejection state, reference records, receipts, links, and findings.

- A shared-context change makes **every non-rejected case in that batch with an accepted analysis stale**, not only the case acted on. Changes include a correction or confirmed link on any case, an authorized rejection, and a new occurrence ingested into the batch.
- A decision that changes no snapshot content (an exception resolution, or an attempted resolution that is not accepted) is not a context change.
- Each affected case stays stale until its **own** accepted rerun on the new snapshot. Labels never assume that any affected case has already rerun.
- Affected cases are labeled at three stages: immediately after the change, while reevaluation is pending, and after their own accepted rerun (§14.4).
- Rejected cases keep `rejected`. Cases that never had an accepted analysis stay `pending`.
- Selective invalidation would change these labels. It would need a new contract version.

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

Labels are evaluation-only (§19.4). Field names are fixture vocabulary, not API names; §17.6 maps them to the accepted 008 components.

| Label group | Contents |
| --- | --- |
| Identity | Plan entry ID; family; batch; split; path; layout; dataset version |
| Expected fields | Per field: expected value (`exact`), `unknown`, or classification; expected provenance targets or `absent` |
| Expected links | Supplier, PO, and PO-line links with expected confirmation basis; expected candidate sets |
| Expected checks | Per scoped key (§19.3): execution state, result, reason code, compared values (`exact` and `display`), required citation targets |
| Expected issues | Category (business exception, input/structure, unsupported), code, line ID or null |
| Expected outcomes | For every affected case (§14.7), at `initial` and at each action-step stage: current business outcome (null when stale), last accepted outcome, freshness, processing, and closability |
| Action steps | Actor and role, action, evidence references, expected input revision and snapshot version, expected resulting state |

**Required citation targets:**

- Price claims cite the invoice line and the PO line.
- Quantity coverage claims cite the invoice line and each contributing receipt line.
- Pricing-notice context cites the email body span.
- Arithmetic claims cite the stated amounts.

**Compared values.** The `exact` compared value is a decimal compared by value with the runtime's wire value (§5.2): a label `40.0000` matches wire `"40"`. The source text it came from is checked separately through the citation's raw text. The `display` value is a presentation string and is never compared with the wire string.

## 17. Open dependencies

### 17.1 Interface requirements (no owner agreement recorded)

Each row states the behavior the contract needs. The mechanism, schema, and naming are left to the owning story. §17.4 records what the delivered 005/006 schema supports, §17.5 lists the story owner's decisions and what remains, and §17.6 records the story owner's acceptance of the delivered 008 interface for M1, M2, M7, M8, and M9.

| ID | Required behavior | Owner story | Left to the owner |
| --- | --- | --- | --- |
| M1 | Quantity (3 dp), unit price (4 dp), and money (2 dp) are stored and exchanged exactly, without float conversion or rounding | 005 | Column types (capacities adopted for v0.1, §5.5) |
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
| O1 | Initial product adapter is EML-only; TXT returns `unsupported_layout` (user decision November 8, 2026) | [024](../../tasks/xSyncrAI-024.md) |
| O3 | Approved fixed ordered CSV schemas and versioned EML metadata/citation adapter; automatic post-validation normalization with persistent recovery; implementation/acceptance pending | [024 design](../../openspec/changes/archive/2026-11-11-normalize-structured-evidence/design.md) |

### 17.3 Service-owned mechanisms (not fixture-covered; not implemented)

| Mechanism | Owning stories |
| --- | --- |
| Stale-result rejection; late results cannot overwrite decisions | 038, 039, 041 |
| Decision concurrency, expected version, idempotency | 040 |
| Persistence and recovery | 039, 045, 063 |
| Runtime and role isolation from labels | 006, 019 |
| Model unavailable and explanation fallback (C10) | Service verification for 049/050 |
| Conflicting or injected email (C11) | 020 and extraction/explanation tests |

### 17.4 Alignment against delivered 005/006 storage (recorded 2026-10-29)

Evidence is the reviewed [005 data model](../architecture/xSyncrAI-PostgreSQL-Data-Model.md) and the 006 migration assets (`backend/migrations/versions/app_0001`, `app_0002`, and `database/evaluation/migrations/versions/eval_0001`), which are parity-tested against the [005 reference SQL](../architecture/ddl/README.md). Test results are cited from [005](../architecture/ddl/VERIFICATION.md) and [006](../../database/VERIFICATION.md) evidence; this review read them and ran no database or service tests.

Column meanings:

- **Storage** says whether the schema can hold what the requirement needs. It is not owner sign-off; the 005 and 006 owners are unassigned in the backlog, and no owner agreement is recorded.
- **Interface decision** names any decision still open.
- **Runtime enforcement** names the service work that must enforce the behavior. None of it is implemented.

| ID | 005/006 evidence | Storage | Interface decision | Runtime enforcement |
| --- | --- | --- | --- | --- |
| M1 | Domains `app.qty`, `app.price`, `app.amount`: unconstrained `NUMERIC`, finite, absolute value below 10^12, 10^12, and 10^16, `VALUE = trunc(VALUE, scale)`, signed. 005 `verify.sql` rejects NaN, Infinity, `1e12::app.qty`, and `1e16::app.amount`, and keeps `-50.00` exactly | Compatible; adopted (§5.5) | Settled for fixtures; `out_of_range` approved (§5.4). HTTP decimal strings: 008 accepted 2026-11-02, unchanged in 2.0.0 (§17.6) | Adapter classification (024); exact decimal context (048); decimal strings over HTTP (008) |
| M2 | `app.source_id` 1–256, `C` collation, `^[A-Za-z0-9_./-]+$`; `app.source_records.source_record_id` raw `text`, unique per document; `app.ingestion_occurrences.idempotency_key` raw `text`; UUID primary keys; source references are text, not foreign keys; `app.short_text` at most 4,096; line and PO-line numbers and `receipt_line_id` are nullable `integer` without a positivity check; the raw invoice line number is kept as text in `app.source_rows.claimed_line_number`; no uniqueness on logical reference keys (005 `verify.sql`: repeated line numbers stay separate rows, duplicate invoices are not rejected) | Compatible. Every existing fixture value fits the adopted capacities (§17.5) | Settled for fixtures: grouping by document (§7.1), capacities (§5.5), identifier separation (§7.6). Identifier exchange over HTTP: 008 accepted 2026-11-02 (§17.6); keys exclude NUL. Document identity mapping: 008 2.0.0 accepted 2026-11-02 | Adapter validation and raw preservation (024); identifier exchange (008) |
| M3 | `app.batch_snapshots.composition` must hold arrays `registry`, `reference_records`, `receipts`, `links`, `findings` and object `completeness` (constraint `snapshot_composition_shape`); rows are immutable (trigger `immutable_batch_snapshots`); unique per batch context version; content fingerprint. The data model defines registry entries with case ID, input revision, values, and rejection state, and links with candidates and confirmation basis | Compatible for the required contents; SQL checks top-level shape only | Settled for fixtures: batch-wide invalidation adopted (§14.7) and labeled for every affected case (manifest §7.3) | Full payload validation before freezing (038, 041) |
| M4 | `item_code app.source_id` on `app.case_line_revisions`, `app.purchase_order_line_versions`, and `app.receipt_line_versions` | Compatible | None | Population by adapters (024) |
| M5 | `evaluation.sealed_datasets` and `evaluation.labels` (`eval_0001`) are granted only to `xs_evaluator`; labels have no foreign key into `app`. 005 `verify.sql` denies `evaluation.labels` to `xs_app`, `xs_sync`, `xs_client`, and `xs_workflow`; 006 evidence records evaluation denial for every runtime login and the app/workflow migrators | Database role isolation compatible | None for the database boundary | Filesystem, model, and prompt access; seed storage; freezing and the held-out workflow (019); metric publication (042) |
| M6 | `app.issues` unique on `(case, check_type, subject_key)` with category `business`, `input`, or `unsupported`; immutable `app.issue_observations` with scope fingerprint, version, content, and `uncertain`; `app.decision_scopes` points to one observation; trigger `validate_resolution_scope` allows scopes only for `business` issues and `resolve` decisions. 005 `verify.sql`: temporary uncertainty keeps the same scope | Compatible, including §14.5 (input and unsupported issues cannot be resolved) | None for 016 | Subject-key and scope-content definitions (048); resolution applicability and renewed review (040, 041) |
| M7 | Stored vocabulary matches §10.1 and §14.4: check `execution_state` and `result`; `app.cases.processing`, `last_accepted_outcome` (no `rejected`), `accepted_is_stale`, and `rejected_at` kept separately; structure issues are stored as `input` on cases and as `structure` in `app.source_findings` | Compatible | Fixture representation approved (null current outcome, §14.4). HTTP representation, enum and field names, and decimal strings: 008 accepted 2026-11-02, unchanged in 2.0.0 (§17.6) | Outcome derivation at import (039); case APIs (041) |
| M8 | `app.field_provenance` with `location_kind` `csv`, `pdf`, `eml_header`, `eml_body`, or `derived` and conditional checks (CSV `record_number > 0`, column, and `text_raw`; PDF `page > 0` and `text_raw`; EML header and `text_raw`; EML body `char_end > char_start >= 0` and `text_raw`; derived snapshot and rule set), optional `bboxes`, separate `text_normalized`, `app.provenance_inputs`, `app.decision_evidence`. 005 `verify.sql`: a PDF citation is valid without boxes | Compatible for location, raw text, normalized text, and optional boxes | Settled for fixtures: references carry occurrence and document key (§9) | Citation validation (offsets, normalization, text support, box geometry) (024, 026); result validation at import (039) |
| M9 | `app.ingestion_occurrences` unique on `(organization, intake_scope, idempotency_key)` with payload fingerprint and an immutability trigger; documents are separate per occurrence, and `content_hash` is not unique. 005 `verify.sql` rejects a repeated key | Compatible | HTTP retry interface (idempotency key, intake-scope naming, payload equality, changed-payload error) and ordered, replay-stable `document_ids`: 008 2.0.0 accepted 2026-11-02 (§17.6). Finished endpoints are not required | Retry handling, fingerprint serialization, staging (022, 023, 027) |
| R1 | `app.case_decisions`: actor, `kind` (`resolve`, `reject`, `request_more`), non-blank `authority_basis` and `rationale`, `expected_version`, and per-case `idempotency_key` with payload fingerprint; `app.decision_evidence` cites provenance; immutable; `app.cases.rejected_at` independent | Compatible | Fixture-only A3 approved (§14.1); product-wide authority model: 040 | Authorization, expected-version conflict, atomic decisions (040); late results cannot overwrite decisions (039) |
| O1 | TXT bytes can be stored as a document; `app.email_versions` holds raw headers, a canonical body, and `normalization_version` | Neutral | Fixture-only `unsupported_layout` approved (§8.4); product-wide support: 024 | Adapter (024) |
| O3 | Raw rows and fields in `app.source_rows`; `schema_version` on source records and typed versions; `app.source_findings` with category `input`, `unsupported`, or `structure` | Compatible | None for 016; adapter contracts follow §6–§8 | CSV and EML adapters (024) |

### 17.5 Owner decisions and remaining alignment

**Decisions recorded by the story owner on 2026-10-29** apply to fixture v0.1 only. They are not agreements by other story owners.

| Item | Decision | Where |
| --- | --- | --- |
| Invoice grouping (M2) | Document identity plus `source_invoice_record_id`; the same ID in different documents creates separate, possibly duplicate, records | §7.1 |
| Provenance identity (M2, M8) | References carry `occurrence_key` and `document_key`; occurrences are not limited to one file; UUIDs, source identifiers, and plan IDs stay separate | §7.5, §7.6, §9 |
| Capacities (M1, M2) | Numeric (§5.5); identifiers, source invoice record IDs, and occurrence keys 1–256 characters; typed `text` 4,096; line numbers 1–2,147,483,647 | §4, §5.5 |
| Classification (M1, M2) | `out_of_range` is an input-validation code; overlapping violations record every applicable finding | §5.4 |
| Freshness (M3, M7) | Batch-wide invalidation; stale means no current outcome, history kept, closure blocked; labels cover every affected case by stage | §14.4, §14.7; manifest §7.3 |
| Reviewer authority (R1) | Synthetic authorized reviewer, fixture v0.1 only | §14.1 |
| TXT (O1) | `unsupported_layout`, fixture v0.1 only | §8.4 |

**Existing fixtures reviewed against the adopted capacities.** Every identifier, text value, line number, and numeric value in this contract's examples and in the enumerated manifest is within capacity. The only out-of-capacity values are the intended §5.4 and §5.6 examples. No development invoice case exercises `out_of_range`. §5.6 enumerates the planned boundary verification instead, and executable coverage remains downstream.

Story 008's [HTTP mapping and examples](../architecture/xSyncrAI-HTTP-Contracts.md#016-alignment-handoff) were cross-checked and accepted by the story owner on 2026-11-02 (§17.6). The same day, the story owner accepted the reviewed release 2.0.0, which states the ordered document mapping and citation conventions. All 008 alignment items are closed for fixture v0.1: the stale current outcome over HTTP, enum and field names, decimal strings, identifier exchange including document identity mapping, and the intake retry contract. The backlog dependency on 008, which is Done, stays in place.

**Final review:** the story owner's final documentation review of this contract and the manifest passed on 2026-11-02 at commit `201ade6`, by artifact inspection. No generator, adapter, or harness exists (§1).

Everything else in §17.3–§17.4, and the runtime enforcement listed in §17.6, is an implementation obligation already defined for another story. This includes adapters (024), provenance validation (026), snapshot validation (038, 041), import (039), decisions (040), Decimal context (048), and held-out isolation (019). None of it blocks 016, and no agreement by those owners is claimed.

### 17.6 Acceptance of the delivered 008 HTTP foundation (recorded 2026-11-02)

**Authority.** On 2026-11-02 the story owner, Hao Huynh, accepted the interface choices delivered by story 008 in business foundation release 1.0.1 for fixture v0.1, after the cross-check below. Later the same day, the story owner accepted the reviewed release 2.0.0 for its document mapping and citation interface, which closes gap B1. That acceptance does not approve the inherited registration or verification functionality, and does not claim that runtime intake, persistence, or retries are implemented. This is the 016 owner's acceptance of a delivered and reviewed 008 interface. It is not a new agreement by another person or story owner; 008's owner is unassigned in the backlog. It implements and verifies no endpoint, worker, or runtime enforcement.

**Release.** This contract cites [release 2.0.0](../../backend/contracts/releases/2.0.0/business-foundation.openapi.json), delivered in commit `7ce65d1fcfe974084cea2a2fdf6257c10d63054f` on `main`. That release includes its [manifest](../../backend/contracts/releases/2.0.0/manifest.json), [migration plan](../../backend/contracts/releases/2.0.0/migration-plan.md), [component examples](../../backend/contracts/releases/2.0.0/examples/components.json), [retry examples](../../backend/contracts/releases/2.0.0/examples/retries.json), [intake mapping examples](../../backend/contracts/releases/2.0.0/examples/intake-mapping.json), and [citation examples](../../backend/contracts/releases/2.0.0/examples/citations.json). `backend/contracts/CURRENT` names 2.0.0. The manifest keeps its immutable `candidate` publication state, as 1.0.1's does; review is recorded outside the release.

The cross-check compared the 2.0.0 business foundation with the accepted 1.0.1, ignoring descriptions:

- The only wire difference is `uniqueItems: true` on `IntakeOccurrence.document_ids`, plus `info.version`.
- `CsvLocation`, `EmlLocation`, `EvidenceReference`, and `IntakeOccurrence` gained descriptions, and the models gained two validators: distinct `document_ids`, and an EML `text_raw` length equal to `end - start`.
- All 40 component example names are unchanged. Only `csv-evidence`, `same-hash-new-occurrence`, and `no-label-leak` changed, from `record` 1 to 2. `retries.json` is byte-identical.

Every state, decimal, key, and retry choice accepted from 1.0.1 is therefore carried unchanged, and the mappings below hold for 2.0.0. Its application snapshot is byte-identical to 1.2.0's and carries unreviewed registration (1.1.0) and verification (1.2.0) operations, which 016 does not rely on or approve. A later change to these components requires rechecking this section; relabeling is not enough. Immutable releases are not edited.

**Basis.** The cross-check read the JSON Schemas, the 40 component examples and 11 retry rows, the semantic validators in `backend/src/contracts/foundation.py`, the [HTTP contract guide](../architecture/xSyncrAI-HTTP-Contracts.md), and the maintained [business API specification](../../openspec/specs/business-api-contracts/spec.md). Every §14.4 state row was checked against the `CaseState` validator rules, then rechecked against the 2.0.0 models: 16 state rows, 17 key, identifier, and decimal probes, 5 EML header names, and 24 fixture failure codes behave as mapped. No delivered choice contradicts this contract, and gap B1 is closed (below).

#### State and check vocabulary (M7)

| Fixture (§10.1, §14.4, §16) | 008 2.0.0 (unchanged since 1.0.1) | Notes |
| --- | --- | --- |
| Processing | `CaseState.processing`, the same five values | — |
| Freshness current, stale, or none (never accepted) | `analysis_freshness` `current`, `stale`, or null | The validator requires null exactly when no analysis has been accepted |
| Current business outcome; null when stale | `current_outcome`; null only for a stale, non-rejected case | The validator rejects a stale case with an outcome or closure (`stale-cannot-clear`) and a never-analyzed case with a null outcome (`not-analyzed-not-null-outcome`) |
| Last accepted outcome, or none | `last_accepted_outcome`, or null | The wire enum also admits `pending`. §14.5 never derives `pending` from an accepted analysis, so labels never use it, and runtime derivation (039) must not emit it |
| Closable; rejected is "not applicable" | `can_close`; false for a rejected case | The validator allows true only for a current `auto_cleared` or `human_resolved` case |
| Unchanged rerun queued, running, or failed | `processing` changes; freshness stays current; `current_outcome` equals `last_accepted_outcome`; `can_close` unchanged | Example `unchanged-failed-rerun` |
| First run failed | `processing` `failed`, freshness null, `current_outcome` `pending` | Example `first-failed-pending` |
| Authorized rejection | `current_outcome` `rejected`; other dimensions unchanged | Example `rejection-wins` |
| Check execution state | `CheckObservation.execution_state`, the same four values | A different field from outcome `pending` |
| Check result, only when completed | `result`, non-null exactly when execution is `completed` | Examples `incomplete-cannot-pass` and `completed-needs-result` |
| Issue category: business exception, input or structure, unsupported | `issue_category` `business`, `input`, `unsupported` | Structure findings become `input` at the case boundary. A processing failure is an execution state plus `failure_code`, not a category |
| Failure codes (§10.2, fixture vocabulary) | `failure_code`, a free token without whitespace | Not an enum in 2.0.0; the example codes `unit_mismatch` and `extractor_failed` are illustrative. The code catalogue belongs to 048 and 043 |
| Input revision, snapshot, case version (manifest §7) | `input_revision`, `batch_context_version`, `case_version`, `expected_case_version`, as `Revision` strings | Labels give ordinal or relative revisions ("revision 1", "new revision"). Evaluation maps them to the strings the harness records and compares them as integers, never as JavaScript numbers |

#### Decimals (M1, M7)

- `Quantity`, `UnitPrice`, and `StatedAmount` accept exactly the §5.1 lexical form with the value-based scales 3/4/2 and the §5.5 capacities. `DerivedDecimal` is uncapped, like §5.5 derived values. Unknown is null, never zero.
- **Value-preserving canonicalization.** The 008 validator removes redundant trailing zeros and normalizes zero, so source `40.0000` crosses as `"40"`, and `-0.00` crosses as `"0"`. The value is unchanged; `-0` is zero and is not `unsupported_negative_amount`.
- **Comparison.** Expected `exact` values are compared by exact decimal value, never as strings or floats (§5.2, §16). The original source text is preserved separately as cited raw text, and provenance support is checked against it. Display formatting, such as `$4,000.00`, is not required to equal the wire string.
- Malformed, excess-precision, and out-of-capacity values never occupy a typed decimal field. The field is null, and the raw text and findings travel as evidence (§5.4). The refused examples `excess-quantity`, `out-of-range`, `exponent`, `numeric-money`, and `nonfinite` match the §5.4 classes.
- A negative value that fits is valid on the wire and remains unsupported business input (`signed-preserved-not-business-approved`).

#### Identifiers and evidence (M2, M8)

| Fixture | 008 2.0.0 | Rule |
| --- | --- | --- |
| `id` business identifiers | `SourceIdentifier` | The same character set and 1–256 length |
| `key` values: `source_invoice_record_id`, `occurrence_key`, `document_key` | `OpaqueKey`: 1–256 characters, U+0000 excluded, no trimming or folding | §4 excludes NUL accordingly. The namespaces stay separate even though they share a representation |
| `source_invoice_record_id` | `EvidenceReference.source_record_key` | The wire `source_record_id` is the source record's UUID, not this key |
| `occurrence_key` | `RetryIdentity.idempotency_key`, a body field | Never in an evidence reference; the runtime occurrence is the UUID `occurrence_id` |
| `document_key` | Not sent | The harness maps it to the UUID `document_id` by position in the ordered file list (gap B1, closed) |
| Plan IDs (`DC`, `DB`, `AS`, and others) | Not sent | Evaluation-only (§7.6, §19.4) |
| CSV `record_number`, `column` | `CsvLocation.record`, `column` | 1-based with the header as record 1, as in 005 `app.source_rows.record_number`; stated normatively in 2.0.0. `text_raw` is the RFC 4180-parsed field value |
| PDF `page`, `bboxes` | `PdfLocation.page`, `bboxes` | Boxes are optional; the §9 coordinate convention applies to scoring |
| EML `header`, `text_raw` | `EmlLocation` with `part` `header`, `header_name`, `start`, `end` | v0.1 header names fit `SourceIdentifier`. Offsets index the stored raw header value; a whole-value target is `[0, length)`, and `text_raw` equals the slice. A repeated header is not cited. v0.1 scores header citations by name and text |
| EML `char_start`, `char_end` | `part` `body`, `start`, `end` | Code points on the LF-canonical decoded body, as in the 005 data model and 2.0.0. `text_raw` equals the slice. Fixture targets are non-empty; the wire also admits an empty span |
| Derived-value references | No 2.0.0 location variant | Payload owned by 043 and 039; storage has `derived` provenance |
| `text_raw`, `text_normalized` | Same names | — |
| Content hash | `content_hash`, SHA-256 hex | Never identity (`same-hash-new-occurrence`) |

**Runtime UUID mapping.** The harness:

1. creates or selects a runtime batch for each manifest batch and records its batch UUID. The intake scope is `owner-batch:<batch UUID>`; v0.1 defines no client-request ingestion;
2. submits each occurrence with its `occurrence_key` as `idempotency_key` and an ordered file list, and records the returned `IntakeOccurrence.occurrence_id` and `document_ids`;
3. maps the `document_key` at position `i` of its submitted file list to `document_ids[i]`, as 2.0.0 guarantees. It checks that the list length equals the file count and that the IDs are distinct, and on a replay that the list is identical. File name and content hash are never used. A response for a partially admitted intake is not part of the guarantee, so the harness records it as a failed ingestion rather than a mapping;
4. maps source records and cases through (document UUID, `source_record_key`) and records the case UUIDs that the case APIs return (036, 041).

Evaluation translates runtime UUIDs through this record into plan IDs and expected labels. The record and the labels are evaluation-only (§19.4). Nothing sent to runtime contains plan IDs, labels, family or split metadata, or seeds. That covers keys, file names, batch names, and any other harness-supplied text. Occurrence and document keys stay opaque (§7.5). The closed 2.0.0 `EvidenceReference` refuses extra fields (example `no-label-leak`).

#### Retry identity and payload equality (M9)

**Agreed interface** (008, accepted here; unchanged from 1.0.1 and extended in 2.0.0):

- **Identity:** the authorized organization, the server-derived intake scope (`owner-batch:<batch UUID>` or `client-request:<upload request UUID>`), and the body `idempotency_key`. Organization and scope come from authorized server context, never from caller claims.
- **Payload equality:** the ordered file list with server-computed SHA-256 and byte length, validated file name and type metadata, and immutable normalized metadata. Changing order, name, type, or content changes the payload. Caller-supplied fingerprints are never trusted.
- **Outcomes:** the same scope, key, and payload return the original occurrence, with no new occurrence, document, or source record. The same scope and key with a changed payload return 409 `idempotency_conflict`, with no new ingestion. A new key creates a new occurrence, even for identical bytes. The same key in a different scope is a separate occurrence (example `distinct-scope`).
- **Ordered mapping on replay (2.0.0):** a replay returns the identical ordered `document_ids`, and a reordered file list conflicts (`replay-identical-mapping`, `reordered-retry-conflicts`).

**Fixture harness convention** (016):

- Each planned ingestion has one occurrence key. Every retry reuses it with byte-identical files in the same order, with the same names and types.
- Distinct planned ingestions use different keys, including byte-identical ones such as the DC08 and DC09 PDFs (manifest AT05).
- A file name participates in payload equality but is still not document identity (§7.5).

**Downstream runtime work** (not agreed or verified here):

- Canonical fingerprint serialization, staging and finalization, persistence, and concurrent retries.
- Authorization and revocation during retries, client single submission, and bounded `Retry-After`.
- Persisting enough to reproduce the ordered mapping on every replay, by a mechanism 022 and 027 choose, and defining the ordered file list for staged flows.

These belong to 022, 023, and 027. No exactly-once processing is claimed. The decision retry rules (`version_conflict` versus `idempotency_conflict`, unchanged since 1.0.1) are compatible with R1 but belong to 040. Workflow request retries belong to 038 and 043.

#### Gap B1: document identity mapping (closed 2026-11-02)

**History.** The 1.0.1 follow-up review found that no delivered source guaranteed how `IntakeOccurrence.document_ids` corresponds to submitted files. With same-named and byte-identical files allowed in one occurrence (§7.5), neither file name nor content hash can identify a document. B1 was therefore recorded as blocking.

**Resolution.** Release 2.0.0 states the guarantee, through the [`IntakeOccurrence`](../../backend/contracts/releases/2.0.0/business-foundation.openapi.json) description, `uniqueItems` on `document_ids`, a model validator, and the maintained `business-api-contracts` requirements:

- **Ordered correspondence:** `document_ids` has exactly one distinct document UUID per admitted file, and position `i` identifies the document admitted for position `i` of the payload's ordered file list, the list used for payload equality.
- **Stable replay:** the same authorized organization, intake scope, idempotency key, and an equal payload return the original occurrence and an identical ordered list. A reordered list is a changed payload and returns 409 `idempotency_conflict`.
- **Distinct entries:** same-named and byte-identical files keep distinct entries and document UUIDs.
- **Admission is not validation:** a later quarantine or validation failure keeps the UUID and position. Partial admission is outside the guarantee; no `IntakeOccurrence` is returned for it.

**Evidence.** [`examples/intake-mapping.json`](../../backend/contracts/releases/2.0.0/examples/intake-mapping.json) has 10 cases checked by `check.py`:

- valid: `multi-file`, `duplicate-file-names`, `identical-bytes`, `identical-bytes-and-name`, `replay-identical-mapping`, and `reordered-retry-conflicts`;
- refused: `partial-admission-cannot-claim-mapping` (length mismatch), `duplicate-document-ids`, `replay-reordered-list`, and `replay-new-occurrence`.

**Effect on 016.** Runtime UUID mapping step 3 above is defined by position, and M2, M8, and M9 are closed. No business rule, label, key, or dataset case changes. Whether intake implementations (022, 027) actually persist and reproduce the mapping is runtime work, not verified here.

#### Citation conventions (2.0.0)

- **CSV record numbering.** 2.0.0 states that `CsvLocation.record` is 1-based and counts the header as record 1, the convention of §9 and 005 `app.source_rows.record_number`. The components examples `csv-evidence`, `same-hash-new-occurrence`, and `no-label-leak` now cite `record` 2 for `INV-007`. In [`citations.json`](../../backend/contracts/releases/2.0.0/examples/citations.json), `csv-first-data-row` and `csv-multiline-field-is-one-record` pass, while `csv-header-record-for-data-value` is refused. 016's numbering is unchanged. The 1.0.1–1.2.0 example copies stay immutable and remain semantically incorrect.
- **EML body citations.** `start` and `end` are 0-based code points on the LF-canonical decoded body, as in §9, and `text_raw` equals the slice; the model rejects a length mismatch. The §9 example (`$105.00`, offsets 61–68) is exactly 2.0.0 case `eml-body-span`.
- **EML header citations.** `start` and `end` index the header field's raw value exactly as the email version stores it, excluding the field name and colon, and `text_raw` equals the slice. A fixture header target maps to `header_name` with offsets `[0, length)` of the stored value for a whole-value target. The §9 `Date` example is 2.0.0 case `eml-header-whole-value`. v0.1 labels still score header citations by `header_name` and `text_raw`.
- **Repeated headers.** A name-only header location is valid only for a field that occurs once, compared case-insensitively. A repeated field is not cited by location and is reported explicitly as ambiguous (`repeated_header_ambiguous`), never resolved by choosing an occurrence. v0.1 cites only `From`, `To`, `Date`, `Subject`, and `Message-ID`, each at most once per fixture message.

#### Remaining non-blocking notes

- The 008 Python validator counts `OpaqueKey` length in code points, as this contract does. Schema-only consumers need Unicode-aware regular expressions to count the same way.
- Check type, check scope (line, PO-line key), compared values, and derived provenance are not part of the 2.0.0 components. They belong to the 043 payload and the 048 rules.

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

Database storage: the `evaluation` schema is reachable only by the evaluator role, and runtime database roles are denied (§17.4 M5). Filesystem, model, and held-out workflow isolation remain with story 019 (M5).

## 20. Change log

| Version | Date | Change |
| --- | --- | --- |
| v0.1 draft | 2026-10-28 | Initial contract from the xSyncrAI-016 exploration; interface alignment pending |
| v0.1 draft | 2026-10-29 | Aligned with delivered 005/006 storage: numeric capacities adopted (§5.5) with out-of-capacity classification (§5.4); storage facts for identifiers, text, and integers (§4, §7.6); evidence table (§17.4) and remaining decisions (§17.5) |
| v0.1 draft | 2026-10-29 | Owner decisions: document-scoped grouping, document keys in provenance, identifier/key/text/line-number capacities, `out_of_range` with overlapping findings, batch-wide stale semantics (§14.7), fixture-only A3 and TXT rules (§17.5) |
| v0.1 draft | 2026-11-02 | Story owner accepted the delivered 008 HTTP foundation 1.0.1 (§17.6). `key` excludes U+0000 (§4, §5.4, CB23); canonical wire decimals are compared by value (§5.2, §16); the fixture field `occurrence_id` is renamed `occurrence_key` so it is distinct from the application occurrence UUID; runtime UUID mapping and retry conventions are recorded (§7.5, §7.6, §17.6) |
| v0.1 draft | 2026-11-02 | Follow-up: document identity mapping recorded as blocking gap B1, since no delivered contract guarantees `document_ids` correspondence; CSV example record base and EML header offsets recorded as required clarifications (§17.5, §17.6) |
| v0.1 draft | 2026-11-02 | Story owner accepted the reviewed 008 release 2.0.0 (commit `7ce65d1`): B1 closed by ordered, replay-stable `document_ids`; CSV record base and EML body/header offsets reconciled; repeated headers reported, not selected. States, decimals, keys, UUID mapping, and business rules unchanged (§7.6, §17.4–§17.6) |
| v0.1 | 2026-11-03 | Pointer only, no rule change: xSyncrAI-020 adds the additive development dataset in [manifest v0.2](xSyncrAI-Fixture-Manifest-v0.2.md) under these rules, with its gaps in that manifest's missing-rule register |
