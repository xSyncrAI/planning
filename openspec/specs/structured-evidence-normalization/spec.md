# structured-evidence-normalization Specification

## Purpose

Normalize validated structured and saved-email evidence into durable source records, exact typed interpretations and reproducible source references before finalization and business analysis.

## Requirements

### Requirement: Automatic recoverable normalization
The application SHALL automatically discover admitted documents with current successful security validation, persist per-document normalization progress and resume after restart. Claims SHALL expire and fence obsolete completions. Upload requests SHALL NOT perform normalization. Retryable infrastructure failures SHALL remain distinct from terminal adapter failures.

#### Scenario: Crash after claim
- **WHEN** a normalizer stops after claiming a validated document
- **THEN** another normalizer can reclaim it after lease expiry and the obsolete claimant cannot publish

#### Scenario: Security gate not satisfied
- **WHEN** a document is unadmitted, pending validation or security-rejected
- **THEN** no business adapter consumes it and no normalized output is published

### Requirement: Validated byte identity and bounded interpretation
Normalization SHALL consume only private bytes matching the document's current validated hash, size and security policy. Interpretation SHALL have enforced memory, time and output limits without network, arbitrary filesystem or process access. Missing, changed or unattributable bytes SHALL fail closed and remain retained for inspection.

#### Scenario: Bytes replaced after validation
- **WHEN** stored bytes differ from their successful validation attestation
- **THEN** normalization publishes no output and reports a safe integrity failure

#### Scenario: Adapter exceeds a limit
- **WHEN** interpretation exceeds an enforced resource bound
- **THEN** its process is stopped and reaped, no partial output becomes usable and a safe resource-limit result remains visible

### Requirement: Fixed versioned CSV mappings
CSV adapters SHALL support invoice, supplier, PO and receipt schemas from fixture contract v0.1 sections 6 and 8 using exact ordered headers, UTF-8, comma delimiters and RFC 4180 quoting. Missing, extra, repeated, reordered or unknown headers and inconsistent row widths SHALL produce mapping failures. File names SHALL NOT select record kind or business identity.

#### Scenario: Valid schema under another filename
- **WHEN** a validated CSV named `input.csv` has the exact supplier header
- **THEN** it uses the supplier adapter regardless of its filename

#### Scenario: Duplicate header or short row
- **WHEN** a CSV repeats a header or contains a row with fewer cells than its declared schema
- **THEN** normalization reports `invalid_mapping`, retains the source document and publishes no partial normalized records for it

### Requirement: Lossless source records and classifications
Adapters SHALL retain original documents, raw CSV rows and parsed cell values separately from typed interpretations. Missing, malformed, excess-precision, out-of-range and unsupported values SHALL remain distinguishable under fixture contract sections 4 and 5. All applicable findings SHALL survive; invalid fields SHALL NOT discard their source rows or valid sibling fields.

#### Scenario: Invalid quantity with a valid invoice number
- **WHEN** a mapped invoice row contains quantity `40.0001` and a valid invoice number
- **THEN** its raw quantity, excess-precision finding, location and valid invoice number remain stored while usable quantity is unknown

#### Scenario: Overlapping violations
- **WHEN** a line amount is `-10000000000000000.00`
- **THEN** both capacity and unsupported-negative findings remain stored and the typed value is unknown

### Requirement: Exact numeric and missing-value behavior
Numeric validation SHALL use exact decimal values, canonical CSV syntax, quantity/price/money scales 3/4/2 and absolute capacities below 10^12/10^12/10^16. Meaningful excess precision SHALL NOT be rounded into validity. Missing amounts SHALL remain unknown. Typed decimal exchange SHALL use canonical strings while preserving original text.

#### Scenario: Redundant zeros and missing tax
- **WHEN** a row contains quantity `40.0000` and blank tax
- **THEN** quantity is exactly 40, its raw text remains `40.0000` and tax remains unknown

#### Scenario: Noncanonical numeric syntax
- **WHEN** a quantity contains `007`, `1e3`, surrounding whitespace or `NaN`
- **THEN** it is malformed and preserved as raw evidence rather than coerced

### Requirement: Stable grouping without hidden conflict resolution
Invoice rows SHALL group only by document and valid source invoice record ID. Repeated line numbers, disagreeing headers and reference-key conflicts SHALL preserve all source occurrences and explicit findings without choosing a winner, summing duplicates or silently creating additional invoices. Business keys and hashes SHALL NOT merge separate ingestions; source references SHALL remain unconfirmed.

#### Scenario: Same source ID in separate documents
- **WHEN** two documents each contain `SIR-0001`
- **THEN** they retain distinct source records and remain distinct on upload replay and normalization recovery

#### Scenario: Conflicting invoice header
- **WHEN** two rows grouped as one invoice have different invoice dates
- **THEN** both values and row locations survive, the date is unknown and a structure finding records the disagreement

#### Scenario: Conflicting receipt evidence
- **WHEN** two reference occurrences share a receipt-line key but disagree on quantity
- **THEN** both interpretations remain attributable and their key remains unresolved rather than selecting or combining quantities

### Requirement: Malformed source keys remain attributable
Missing or invalid structural source keys SHALL NOT cause evidence loss or be replaced with invented business identifiers. Such rows SHALL remain individually attributable with findings and no usable logical grouping. Adapter-generated technical identities SHALL be distinct from source-provided identifiers.

#### Scenario: Missing invoice record ID
- **WHEN** a mapped invoice row has a blank `source_invoice_record_id`
- **THEN** the row and cell locations remain retained, a structural finding is recorded and no inferred invoice grouping is created

### Requirement: Reproducible CSV references
Every mapped CSV field SHALL retain occurrence/document identity, 1-based CSV record number counting the header, exact column name and cited parsed cell text. Quoted multiline cells SHALL count as one CSV record. Raw cell citations SHALL remove CSV quoting escapes only, without trimming, case folding or citation normalization.

#### Scenario: Multiline address
- **WHEN** record 2 contains a quoted address spanning two physical lines
- **THEN** its address citation retains the parsed line break and the next row is record 3

### Requirement: Saved-email normalization
The initial saved-email adapter SHALL support only validated single-part plain-text EML. It SHALL retain available raw From, Date, Message-ID, To and Subject values, parsed sender/date when unambiguous, and the canonical body under a recorded normalization version. Missing, invalid or repeated metadata SHALL remain explicit without inventing sender, date or identity. Email contents SHALL confer no authority.

#### Scenario: Missing sender or invalid date
- **WHEN** a security-validated EML has no From field or an invalid Date
- **THEN** its available headers and body remain stored, absent or malformed metadata is classified and no sender/date is invented

#### Scenario: Repeated subject
- **WHEN** a validated message repeats Subject case-insensitively
- **THEN** all raw occurrences remain retained, the metadata is ambiguous, a repeated-header finding is recorded and no unique Subject citation is emitted

### Requirement: Reproducible EML references
EML body references SHALL index the decoded body with CRLF and lone CR converted to LF and no other normalization, using zero-based Unicode code-point offsets with exclusive ends. Unique header citations SHALL slice the stored raw field value excluding name and colon. Cited text SHALL equal the referenced slice and repeated headers SHALL NOT receive name-only citations.

#### Scenario: Unicode body and line endings
- **WHEN** a body contains non-ASCII characters and mixed CRLF/CR line endings
- **THEN** persisted offsets reproduce the exact cited canonical substring without byte indexing or whitespace collapse

### Requirement: Explicit unsupported and deferred layouts
Validated TXT SHALL return terminal `unsupported_layout`. Validated PDF SHALL receive isolated, credential-free structural preparation for supported P1/P2 invoices, distinct from completed field extraction. Unsupported PDFs SHALL retain explicit limitations. Neither disposition SHALL change security validation, remove evidence or prevent supported siblings from normalizing.

#### Scenario: Mixed intake
- **WHEN** an admitted occurrence contains valid supplier CSV, TXT and a supported PDF that pass security checks
- **THEN** CSV normalizes, TXT reports unsupported layout and PDF reports structure prepared with semantic extraction pending, preserving original identities and security states

#### Scenario: Unsupported PDF structure
- **WHEN** a PDF is scanned, rotated, image-bearing, multipage, outside P1/P2 layouts or exceeds five invoice lines
- **THEN** preparation reports an explicit unsupported limitation without model calls, partial usable output or silent truncation

### Requirement: Atomic idempotent publication
For one document and adapter version, source records, raw rows, findings, typed interpretations and source references SHALL become visible atomically with the completed normalization state. Retries SHALL reuse published identities without duplicate records or typed versions. Publication SHALL recheck current claim, organization authority, reset fences and validation identity.

#### Scenario: Publication fails midway
- **WHEN** a database failure interrupts publication
- **THEN** no subset becomes visible and recovery can retry without duplicate records

#### Scenario: Fence changes before commit
- **WHEN** a claim expires, intake authority is disabled or reset fences the organization before publication
- **THEN** the obsolete attempt publishes nothing

### Requirement: Safe scoped normalization inspection
Authorized batch inspection SHALL expose per-document normalization state, adapter/schema version, safe reason and record/finding counts without returning raw content, paths or credentials. Pending, running, retry-wait, succeeded, failed and deferred outcomes SHALL be distinguishable. Existing 401/403/404/503 authorization behavior SHALL precede private evidence access.

#### Scenario: Mapping failure survives restart
- **WHEN** an authorized owner inspects a batch after an invalid-mapping result and API restart
- **THEN** the same failure summary remains visible without source contents or storage keys

#### Scenario: Foreign organization
- **WHEN** an A-authorized reader requests a B-owned or missing batch
- **THEN** both return indistinguishable safe 404 responses without reading private files or returning normalization metadata

### Requirement: Normalization preserves downstream boundaries
Normalization SHALL preserve upload replay mappings and security states without finalizing evidence, setting batch readiness, creating cases, confirming matches, invoking AI or authorizing business outcomes. Source references SHALL be available to later provenance/finalization work without requiring those workflows to reparse raw inputs. Evaluation labels and fixture plan identifiers SHALL NOT enter runtime inputs.

#### Scenario: Successful invoice normalization
- **WHEN** an invoice CSV normalizes without findings
- **THEN** its source and typed fields are available for later finalization but no case, analysis request, clearance or payment authorization is created

### Requirement: Reproducible PDF structural preparation
Preparation SHALL persist document/hash identity, parser version, exact text regions, page locations, technical invoice/line anchors and a fingerprint atomically under a valid claim. It SHALL use validated bytes and enforced parser limits without credentials or network. Technical anchors SHALL NOT assert validated business values or create cases.

#### Scenario: Restart after preparation
- **WHEN** preparation is retried against the same admitted document, bytes and parser version
- **THEN** it reuses the published anchors and fingerprint without creating duplicate source identities or cases

#### Scenario: Parser exceeds deadline or evidence changes
- **WHEN** the parser exceeds its limit or current evidence no longer matches validated identity
- **THEN** preparation publishes no usable partial result, stops and reaps the parser and exposes a safe failure

#### Scenario: Finalization before preparation completes
- **WHEN** an owner freezes security-validated included PDF membership before structural preparation finishes
- **THEN** finalization retains its existing security-based meaning while analysis readiness remains blocked until supported preparation completes
