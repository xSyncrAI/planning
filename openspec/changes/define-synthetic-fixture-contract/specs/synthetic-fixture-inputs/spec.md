# Spec Delta

## Purpose

Define the record schemas, value rules, identities, supported layouts, and provenance conventions that synthetic procure-to-pay fixture inputs must follow in fixture contract v0.1.

## ADDED Requirements

### Requirement: Versioned fixture input scope
Fixture contract v0.1 SHALL cover one organization, USD only, units `EA` and `BOX` without conversion, and invoices referencing at most one purchase order. Open purchase orders and posted positive receipts SHALL be declared fixture assumptions, not inferred for arbitrary uploads. Returns, reversals, PO lifecycle changes, amendments, and multi-PO allocation SHALL be outside v0.1.

#### Scenario: Out-of-scope input is identified
- **WHEN** a fixture input contains a negative receipt, a non-USD currency, or a unit outside `EA` and `BOX`
- **THEN** the contract classifies it as unsupported input by a declared rule rather than discarding it or treating it as a business exception

#### Scenario: Fixture assumptions are not product policy
- **WHEN** documentation describes open POs or posted receipts
- **THEN** it labels them as v0.1 fixture assumptions rather than rules applied to every uploaded record

### Requirement: Invoice record schema
Invoice records SHALL contain header fields `source_invoice_record_id`, `invoice_number`, `supplier_id`, `supplier_name`, `remit_to_address`, `po_number`, `invoice_date`, `currency`, `tax`, `shipping`, `discount`, `invoice_total`, and line fields `line_number`, `po_line_number`, `item_code`, `quantity`, `unit`, `unit_price`, `line_amount`. Tax, shipping, and discount SHALL be explicit header amounts.

#### Scenario: Multi-line invoice
- **WHEN** an invoice has two lines referencing two lines of its one purchase order
- **THEN** both lines share the same header values and each line has its own line number and PO-line reference

#### Scenario: Missing PO is representable
- **WHEN** an invoice has no PO reference or an unconfirmed PO reference
- **THEN** the record remains valid input with the reference blank or populated and its matching state recorded separately

### Requirement: Reference record schemas
Supplier records SHALL contain `supplier_id`, `supplier_name`, optional `email_domain`, and optional `remit_to_address`. PO records SHALL contain one row per PO line with `po_number`, `supplier_id`, `po_date`, `currency`, `po_line_number`, `item_code`, `description`, `ordered_quantity`, `unit`, `unit_price`. Receipt records SHALL contain `receipt_id`, `receipt_line_id`, `receipt_date`, `supplier_id`, `po_number`, `po_line_number`, `item_code`, `received_quantity`, `unit`.

#### Scenario: One receipt covers several PO lines
- **WHEN** receipt `RCV-301` has line 1 for PO line 1 and line 2 for PO line 2
- **THEN** each receipt line is a separate record keyed by receipt ID and receipt line ID

#### Scenario: Structural reference field is blank
- **WHEN** a receipt line lacks its PO line number
- **THEN** that receipt line is not usable evidence, a validation issue is recorded, and its quantity is never treated as zero

### Requirement: Source record identity
Invoice rows SHALL be grouped by `source_invoice_record_id`, unique within the declared source or batch scope and distinct from application UUIDs, document identities, and content hashes. Distinct record IDs MAY represent duplicate business invoices. Reference keys SHALL be scoped logical identities: supplier ID, PO number plus PO line number, and receipt ID plus receipt line ID.

#### Scenario: Duplicate business invoices remain separate records
- **WHEN** two records have different source record IDs but the same supplier, invoice number, amount, and PO
- **THEN** both records are preserved as separate invoice records

#### Scenario: Repeated rows of the same record
- **WHEN** several rows share one source invoice record ID with distinct line numbers
- **THEN** they form one invoice and header totals are counted once

#### Scenario: Identical reference rows
- **WHEN** two receipt rows have the same receipt line key and identical content
- **THEN** the receipt line counts once and both occurrences keep provenance

#### Scenario: Conflicting reference rows
- **WHEN** two receipt rows share a key but differ in quantity
- **THEN** both occurrences are preserved, a validation issue is recorded, and affected checks cannot use either value

### Requirement: Record structure validation
Repeated header values within one invoice record SHALL agree. A repeated `line_number` within one record SHALL be an explicit validation issue. Neither condition SHALL be resolved by choosing a value, double-counting, or creating another record.

#### Scenario: Conflicting repeated header
- **WHEN** two rows of one invoice record carry different invoice dates
- **THEN** a structure validation issue is recorded and no date is silently selected

#### Scenario: Repeated line number
- **WHEN** one invoice record contains line number 1 twice
- **THEN** a structure validation issue is recorded without summing the lines or splitting the record

### Requirement: Reference relationship validation
Before use, a PO's supplier SHALL resolve to a supplier record, and a receipt line's supplier, PO line, item, and unit SHALL agree with the referenced records. Conflicts SHALL remain visible and block affected checks; conflicting evidence SHALL NOT be omitted while coverage is claimed complete.

#### Scenario: Receipt supplier disagrees with PO
- **WHEN** a receipt line references a PO line belonging to another supplier
- **THEN** the receipt line is ineligible, a relationship issue is visible, and dependent coverage checks for that PO line are unable to evaluate

### Requirement: Canonical numeric lexical form
Structured CSV numeric values and normalized extraction output SHALL match an unsigned or negative decimal with digits on both sides of any decimal point, no exponent, currency symbol, thousands separator, plus sign, or whitespace. Leading zeros SHALL be rejected as a canonical CSV format rule. Non-finite values SHALL be malformed.

#### Scenario: Malformed numeric value
- **WHEN** a CSV quantity is `1,000`, `$5`, `1e3`, `.5`, `NaN`, or `007`
- **THEN** the value is malformed, its raw text is preserved, and it is treated as unknown rather than coerced

#### Scenario: Formatted source text in a PDF
- **WHEN** a PDF shows `$4,000.00`
- **THEN** the raw text is preserved and the normalized output is the unambiguous decimal `4000.00`, or the field is unknown if normalization is ambiguous

### Requirement: Field scale and domain
Quantities SHALL allow at most 3 meaningful decimal places, unit prices 4, and monetary amounts 2, validated by value so redundant trailing zeros are accepted. Quantities and unit prices SHALL be greater than zero, stated line amounts and header amounts greater than or equal to zero. Total precision and range SHALL be agreed with xSyncrAI-005.

#### Scenario: Redundant trailing zeros
- **WHEN** a quantity is `40.0000`
- **THEN** it is valid and equal to 40

#### Scenario: Meaningful excess precision
- **WHEN** a quantity is `40.0001` or a unit price is `33.33335`
- **THEN** an excess-precision validation issue is recorded, the raw value is preserved, and the value is not rounded

#### Scenario: Zero stated line amount
- **WHEN** quantity `0.001` and unit price `1.0000` produce a stated line amount of `0.00`
- **THEN** the amount is within the supported domain

### Requirement: Value classification
Every input value SHALL be classified as present, missing, malformed, excess precision, or unsupported. Missing values SHALL be unknown. Malformed and excess-precision values SHALL be input validation issues with raw values preserved. Valid values outside the v0.1 domain SHALL be unsupported input. An absent field SHALL NOT be classified as a precision failure.

#### Scenario: Missing tax amount
- **WHEN** an invoice omits tax and its layout does not define omission as zero
- **THEN** tax is unknown and never defaults to zero

#### Scenario: Negative credit-note amount
- **WHEN** a line amount is `-50.00`
- **THEN** the value is syntactically valid, preserved, and classified as unsupported credit-note input

### Requirement: Source-provided references
`supplier_id`, `supplier_name`, `remit_to_address`, `po_number`, `po_line_number`, and `item_code` from a source SHALL be raw references until runtime validation confirms links against reference evidence. Confirmation state SHALL NOT come from evaluation labels. Blank references SHALL mean missing source values.

#### Scenario: Supplied supplier ID still requires validation
- **WHEN** an invoice CSV supplies `SUP-NS1`
- **THEN** the supplier link is confirmed only after matching the supplier reference evidence

#### Scenario: Supporting address is not identity
- **WHEN** an invoice remit-to address matches one of two candidate suppliers
- **THEN** the address is displayed as supporting evidence and does not by itself confirm or exclude a supplier

### Requirement: CSV layouts
Invoice, supplier, PO, and receipt CSVs SHALL use UTF-8, comma delimiters, RFC 4180 quoting, a header row with the declared column names, and ISO `YYYY-MM-DD` dates. Invoice and PO CSVs SHALL have one row per line with repeated header fields. Blank cells SHALL mean missing values.

#### Scenario: Two-line invoice CSV
- **WHEN** an invoice has two lines
- **THEN** the CSV contains two rows with identical header values and distinct line numbers

### Requirement: Invoice PDF layouts
v0.1 SHALL support two text-based invoice PDF layouts, P1 and P2, each containing one invoice on one page with at most five lines and the invoice CSV fields except the harness-assigned source record ID. P2 SHALL differ from P1 in label wording, header position, and column order. Both layouts SHALL print the source line number; an extractor-generated row position SHALL NOT substitute for it. Image-only and multi-page documents SHALL be outside v0.1.

#### Scenario: Missing field in a negative fixture
- **WHEN** a fixture intentionally omits tax
- **THEN** the PDF does not print a tax value, overriding the normal practice of printing tax explicitly

### Requirement: Supplier email format
v0.1 SHALL support RFC 5322 single-part `text/plain` UTF-8 EML messages with `From`, `Date`, and `Message-ID`, and optional `To` and `Subject`, without HTML or attachments. Header metadata SHALL be unauthenticated and SHALL NOT confer identity or authority. Whether TXT is also a supported email layout SHALL remain open pending story 024.

#### Scenario: Supplier pricing email
- **WHEN** an EML from a supplier domain announces a new unit price
- **THEN** it is linkable context evidence but does not authorize a price change

#### Scenario: TXT before resolution of the open item
- **WHEN** a TXT file is uploaded while TXT email support is undecided
- **THEN** fixture v0.1 records an explicit unsupported-layout result rather than parsed evidence, and the product-wide decision remains open

### Requirement: Source occurrence identity
Each fixture ingestion SHALL be a distinct occurrence with its own identifier. Retrying the same occurrence SHALL NOT create another source record. Storage deduplication of identical bytes SHALL NOT merge distinct occurrences or source records.

#### Scenario: Byte-identical duplicate PDFs
- **WHEN** two development occurrences upload identical PDF bytes
- **THEN** two source invoice records exist and each links to its own occurrence even if content hashes match

#### Scenario: Retry of one occurrence
- **WHEN** the harness retries an upload with the same occurrence identifier
- **THEN** no additional source record is created

### Requirement: Provenance reference format
Provenance SHALL distinguish raw source text from normalized citation text. CSV references SHALL use 1-based CSV record numbers counting the header and column names. PDF references SHALL use 1-based pages; optional bounding boxes SHALL use PDF points, origin at the top-left of the CropBox, y increasing downward. EML body references SHALL use code-point offsets. Every reference SHALL carry its cited source text; location alone SHALL NOT establish support.

#### Scenario: CSV cell reference
- **WHEN** the first data row's quantity is cited
- **THEN** the reference names record number 2, column `quantity`, and the raw cell text

#### Scenario: PDF reference without boxes
- **WHEN** an extraction path returns a value with its page but no bounding box
- **THEN** the reference is complete if it carries the page and cited source text, and localization is reported as unavailable

#### Scenario: EML body offsets
- **WHEN** an email body containing CRLF line endings is cited
- **THEN** offsets are computed on the decoded body with CRLF and CR converted to LF and no other normalization

### Requirement: Value-only provenance targets
Expected provenance targets SHALL cover the field value only, not its label. Where boxes are recorded, a value spanning several lines SHALL have one box per line. Label locations MAY be recorded for diagnostics but SHALL NOT be scored. Intentionally missing fields SHALL record expected value unknown and expected provenance absent.

#### Scenario: Labeled header value
- **WHEN** a PDF shows `Invoice No: INV-2001`
- **THEN** the target text is `INV-2001` and its box excludes the label

#### Scenario: Missing field target
- **WHEN** a fixture omits quantity and a runtime extracts a quantity
- **THEN** the extraction is scored as an invented value
