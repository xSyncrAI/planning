# synthetic-fixture-rendering Specification

## Purpose

Render the verified development fixture sources of xSyncrAI-017 into the supported invoice PDFs, EML messages, supporting document, and TXT control. Provide their ingestion plans, controlled-extractor test inputs, and expected extraction values and source locations, completing pending rendering labels honestly.

## Requirements

### Requirement: Verified source and preserved 017 output
Rendering SHALL read only development output that verifies against the committed golden digests of its dataset version, or, through the 019 sealing tool, a held-out source verified by its private seal. `render-dataset.json` SHALL record the verified source's dataset version and split, and rendering SHALL refuse a source whose split differs from its profile. It SHALL refuse unverified or modified input, SHALL NOT modify 017 files or goldens, and SHALL write to its own output tree.

#### Scenario: Edited 017 output
- **WHEN** one 017 output file differs from its golden digest
- **THEN** rendering stops, names the file, and writes nothing

#### Scenario: 017 bytes unchanged
- **WHEN** rendering completes
- **THEN** 017 `verify` still passes and no committed 017 file has changed

#### Scenario: Held-out source through the default command
- **WHEN** the public render command is pointed at held-out material
- **THEN** it refuses, because held-out sources are accepted only through the 019 sealing tool

#### Scenario: Source from another dataset version
- **WHEN** a v0.2 source is rendered under the v0.1 selection, or a v0.1 source under v0.2
- **THEN** rendering refuses it, because it does not verify against the selected golden digests

### Requirement: Rendered inventory
Development rendering SHALL produce exactly the documents that the selected dataset's sources declare. For v0.1 that is 18 invoice PDFs (15 real-provider, 3 controlled), the DC04 notice and AS04 email as EML, DC69's supporting PDF, and FC01's TXT file. For v0.2 that is 10 real-provider invoice PDFs, 9 EML messages, and FC02's TXT file. The public command SHALL produce no held-out material; held-out documents are rendered only into the private root by the 019 tool.

#### Scenario: Inventory count
- **WHEN** the v0.1 development fixtures are rendered
- **THEN** each 017 render source is rendered, and the counts are 18 invoice PDFs, 2 distinct EML messages (each ingested in the CSV and PDF runs), 1 supporting PDF, and 1 TXT file

#### Scenario: v0.2 inventory count
- **WHEN** the v0.2 development fixtures are rendered
- **THEN** the counts are 10 invoice PDFs, 9 distinct EML messages, no supporting PDF, and 1 TXT file, each EML message of a two-path batch is ingested in both runs, and the TXT control is ingested in the CSV run only

#### Scenario: Several messages for one batch
- **WHEN** one batch or case has several email messages
- **THEN** each pending citation resolves to the span of its named message, and no citation falls back to another message

### Requirement: Invoice PDF construction
Each invoice PDF SHALL follow its P1 or P2 layout from contract §8.2: one invoice, one US Letter page, a text layer, at most five lines, no images, and no rotation. Each present value SHALL be printed exactly as its source text on one line, without truncation, wrapping, currency symbols, or locale formatting. Descriptions and subtotals are display-only.

#### Scenario: Two-line P1 invoice
- **WHEN** DC13's PDF is rendered
- **THEN** one page shows both lines under the P1 column labels, and each printed value equals its source text

#### Scenario: P2 labels and order
- **WHEN** a P2 invoice is rendered
- **THEN** its header uses `Bill #`, `Dated`, `Purchase Order Ref`, and `Vendor Code` in the right column, and its table follows the P2 column order

### Requirement: Intentionally missing fields stay omitted
A field missing from a fixture SHALL NOT be printed. Neither its value nor a placeholder SHALL appear, and a missing header field's label SHALL be omitted too. Its expected value SHALL be `unknown` and its expected provenance `absent`.

#### Scenario: DC38 without a PO
- **WHEN** DC38's PDF is rendered
- **THEN** no PO label or value appears in its text layer, and its `po_number` label is `unknown` with provenance `absent`

#### Scenario: DC06 without quantity
- **WHEN** DC06's PDF is rendered
- **THEN** the quantity cell of its line is empty, and its expected quantity is `unknown` with provenance `absent`

### Requirement: Byte-identical duplicate pair
A document declared identical to another SHALL be written as the same bytes as that document within one rendering run, after its source content is checked equal. It SHALL still be planned as a separate ingestion with its own occurrence and document keys.

#### Scenario: DC08 and DC09
- **WHEN** the DB1 PDF run is rendered
- **THEN** DC08's and DC09's PDFs have equal SHA-256 digests, and they keep distinct occurrence and document keys

### Requirement: Deterministic document metadata
Rendered PDFs SHALL carry fixed creation and modification dates, fixed producer, creator, and title strings, and a document ID derived from content, with empty author, subject, and keywords, and no XMP, run timestamps, or host information. Metadata SHALL contain no plan IDs, scenario names, layout names, labels, or seeds.

#### Scenario: Metadata inspection
- **WHEN** a rendered PDF's document information is read
- **THEN** it equals the fixed values and contains no fixture-plan or label text

### Requirement: EML rendering
Each email source SHALL render as an RFC 5322 single-part `text/plain` UTF-8 message with CRLF line endings. It SHALL carry the source's `From`, `To`, `Date`, `Subject`, and `Message-ID` exactly once each, plus MIME headers, with no HTML, attachments, or folded headers. The LF-canonical decoded body SHALL equal the source body followed by one line ending.

#### Scenario: Supplier notice
- **WHEN** the DC04 notice is rendered and parsed
- **THEN** each source header appears once with its source value, and the LF-canonical decoded body equals the source body plus one final line ending

### Requirement: Supporting document
DC69's supporting document SHALL render as a one-page text-layer PDF that is not an invoice layout. It SHALL show its source text, including the corrected invoice number, so AS12 evidence can cite it by page, text, and box.

#### Scenario: AS12 evidence target
- **WHEN** DC69's supporting document is rendered
- **THEN** the corrected invoice number appears once in its text layer, with an expected target on page 1

### Requirement: TXT control
FC01's source SHALL render as a UTF-8 plain-text file containing its email-like header lines and body. It SHALL be planned for DB20's initial ingestion and SHALL carry no expected extraction targets, because fixture v0.1 classifies it as an unsupported layout.

#### Scenario: FC01 never parsed
- **WHEN** FC01 is rendered
- **THEN** its expected classification is `unsupported_layout`, and no field, citation, or evidence target references it

### Requirement: Ingestion plans for rendered documents
Rendered documents SHALL have ordered ingestion plans under the 008 2.0.0 ordered mapping, with byte length and SHA-256 per file. Supplemented CSV-run plans SHALL keep each 017 occurrence's key and file entries in order and append evidence files after them. They are separate files that supersede 017's entries only within that plan; 017 output bytes SHALL NOT change. Each invoice PDF SHALL be its own occurrence.

#### Scenario: DB1 initial evidence
- **WHEN** the DB1 CSV-run plan is supplemented
- **THEN** the DC04 notice and the AS04 internal email are appended to DB1's initial occurrence, before any initial analysis, and AS04 adds no ingestion

#### Scenario: DC69 supporting PDF
- **WHEN** the DB1 AS10 occurrence is supplemented
- **THEN** it holds DC69's invoice CSV followed by its supporting PDF, and AS12 adds no ingestion

#### Scenario: PDF run of DB1
- **WHEN** DB1's PDF-run plan is produced
- **THEN** its initial occurrence holds reference CSVs byte-equal to 017's plus both emails, each invoice PDF is its own occurrence, and no invoice CSV is planned

#### Scenario: FC01 initial ingestion
- **WHEN** the DB20 CSV-run plan is supplemented
- **THEN** FC01's TXT file is appended to DB20's initial occurrence

### Requirement: Supporting and evidence document roles
Every rendered document SHALL have a declared evaluation role: invoice document, email evidence, supporting evidence, or unsupported control. Only invoice documents SHALL be expected to create invoice cases. The role SHALL stay in evaluation metadata, and the intake classification it implies SHALL be handed off to the downstream intake stories without being sent to runtime.

#### Scenario: Supporting PDF is not an invoice
- **WHEN** DC69's supporting PDF is ingested with DC69's invoice CSV
- **THEN** its expected invoice-case count is zero, and the intake handoff names this classification requirement

### Requirement: Controlled-extractor outputs
Controlled-extractor outputs for DC16, DC38, and DC39 SHALL be declared test inputs carrying only extracted values with page and box locations. They SHALL carry no cited source text, expected values, links, candidates, results, issues, or outcomes. DC16's output SHALL differ from the document only by the declared injected value.

#### Scenario: DC16 injected value
- **WHEN** DC16's controlled output is produced
- **THEN** its PO number value is the injected misread, located at the printed PO number, and every other field equals the document

### Requirement: Three separate truths for controlled cases
For controlled cases, evaluation SHALL record separately the values printed in the source document, the deliberately injected extractor output, and the expected downstream links, checks, issues, and outcomes. A source target's cited text SHALL be the printed text and SHALL NOT be rewritten to support an injected value.

#### Scenario: DC16 source target
- **WHEN** DC16's labels are read
- **THEN** the `po_number` source target cites the printed PO number, the injected record names the misread value at that location, and the expected checks follow the injected value

### Requirement: Controlled outputs separated from extraction evaluation
Controlled outputs SHALL be stored apart from runtime document inputs and expected labels. They SHALL be identified as recovery and control inputs, and excluded from real-provider extraction-quality metrics and from real-provider run plans.

#### Scenario: Recovery suite reporting
- **WHEN** evaluation inputs are assembled
- **THEN** DC16, DC38, and DC39 appear only in the recovery/control suite, and no real-provider run reads a controlled output

### Requirement: Expected PDF extraction targets
For each rendered PDF field present in the document, labels SHALL give the expected value and a target with document identity, page 1, the printed text, normalized text, and one value-only box in PDF points (top-left CropBox origin, y downward). Boxes SHALL be computed from the layout and font metrics, not read back from a parser.

#### Scenario: Labeled header value
- **WHEN** a P1 invoice prints `Invoice No: INV-007816`
- **THEN** the target text is `INV-007816`, and its box excludes the label

### Requirement: Expected EML targets
Email evidence used by labels or action steps SHALL have targets that follow the 008 2.0.0 conventions. Body spans are code-point offsets on the LF-canonical decoded body, and header targets give the header name with whole-value offsets. The cited text SHALL equal the slice.

#### Scenario: Notice price span
- **WHEN** DC04's price claim cites the supplier notice
- **THEN** the target is the body span of the claimed new price, and its text equals that slice

### Requirement: PDF-path labels preserve 017 semantics
For cases with a CSV and a real-provider PDF path, PDF-path labels SHALL equal the 017 labels in values, classifications, links, issues, check results, codes, compared values, metrics, and outcomes. Only provenance and citation targets SHALL change, to the PDF and PDF-run documents.

#### Scenario: DC03 on the PDF path
- **WHEN** DC03's PDF-path label is produced
- **THEN** its price failure and compared values equal 017's, its invoice price citation is a PDF target, and its PO price citation is a cell of the PDF run's reference CSV

### Requirement: Authored expectations for PDF-only cases
Expected links, issues, checks, PO-line labels, and outcomes for DC16, DC38, DC39, DB4, and DB16 SHALL be authored and validated by the 017 fail-closed check inventory. They describe correct processing of the declared controlled outputs, while expected fields describe the document. No rule engine SHALL supply them, and their initial outcomes SHALL match the manifest.

#### Scenario: DC39 scope
- **WHEN** DB16's labels are produced
- **THEN** DC39's coverage is `unable_to_evaluate` because DC38's unverified extracted item does not narrow scope, as manifest AT18 states

#### Scenario: Omitted inventory slot
- **WHEN** an authored PDF-only case omits a check
- **THEN** rendering fails and names the case and check

### Requirement: Pending-render completion ledger
Rendering SHALL publish a ledger with one entry for every 017 `pending_render` entry. Each entry is resolved as `completed` with its target, as `absent` for an intentionally omitted field, or as still pending with a named owner and reason. Completion SHALL NOT change any settled 017 value or result.

#### Scenario: Ledger coverage
- **WHEN** the ledger is compared with the 017 labels
- **THEN** it has exactly one entry per 017 pending entry, and none is silently dropped

### Requirement: Citation validation
Every CSV and EML target SHALL validate as a 008 2.0.0 evidence location and resolve to its cited text by the 2.0.0 citation semantics. Every PDF target SHALL validate as a 2.0.0 PDF location, and its text SHALL be found by an independent parser on its page within its box.

#### Scenario: Mismatched target
- **WHEN** a target's text differs from its source slice or cell
- **THEN** validation fails and names the target

### Requirement: Text-layer verification
An independent PDF parser SHALL confirm the following for each rendered PDF. It has one page, each expected target's text occurs within its expected box within tolerance, no omitted field's label or value occurs, and the page text has no characters outside the supported character set.

#### Scenario: Box tolerance
- **WHEN** a parser's character boxes for a target are compared with the expected box
- **THEN** each edge differs by no more than the stated tolerance

### Requirement: Visual rendering inspection
Each rendered PDF SHALL be rasterized and checked automatically for ink in every expected value box, clean margins, and non-overlapping text boxes. Separately, rendered images of both layouts, multiline invoices, omitted fields, controlled cases, and the supporting PDF SHALL be visually inspected, and the actual inspection recorded. Automated image checks SHALL NOT count as visual review.

#### Scenario: Invisible text layer
- **WHEN** a value's text layer is present but nothing is drawn in its box
- **THEN** the automated check fails for that target

#### Scenario: Recorded inspection
- **WHEN** rendering is submitted for review
- **THEN** the task record lists which rendered images were viewed, by whom, and what was observed

### Requirement: Reproducibility boundary
Rendering SHALL record its Python, dependency, renderer, and font versions and assets, and be byte-identical for the same inputs and toolchain. Non-PDF outputs SHALL be golden-pinned on any supported toolchain. PDF digests are pinned to the recorded toolchain; elsewhere, digest drift SHALL be reported apart from content defects, and semantic verification SHALL still pass.

#### Scenario: Different toolchain
- **WHEN** verification runs with a PDF writer version other than the recorded one
- **THEN** PDF digest differences are reported as toolchain drift, every non-PDF digest and semantic check passes, and goldens are not rewritten

#### Scenario: Pinned rerun
- **WHEN** rendering is repeated on the recorded toolchain
- **THEN** every output file is byte-identical

### Requirement: Rendered payload isolation
Runtime document inputs and controlled outputs SHALL contain no plan IDs, scenario or family names, layout names, labels, expected values beyond document content, seeds, or render metadata. File names SHALL be neutral. Expected targets, layouts, ledgers, and plan maps SHALL stay in the evaluation tree.

#### Scenario: Leakage scan
- **WHEN** PDF bytes and text, EML, TXT, plans, and controlled outputs are scanned
- **THEN** no plan ID, scenario name, layout name, label vocabulary, or seed is found

### Requirement: Handoff completeness
Every 017 handoff requirement SHALL map to a test, and every 017 render source and `pending_render` entry SHALL be accounted for. The downstream items 017 assigned to xSyncrAI-018 SHALL be delivered or explicitly reassigned.

#### Scenario: Unmapped requirement
- **WHEN** a handoff requirement has no corresponding test
- **THEN** the completeness check fails and names it
