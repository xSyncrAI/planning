# business-api-contracts Specification

## Purpose

Define reusable business API representations that keep case state, evidence identity, analysis context and mutation retries consistent with storage and synthetic-fixture semantics before endpoint implementation.

## Requirements

### Requirement: Separate case state dimensions
The case-state foundation SHALL represent processing, accepted-analysis freshness, current business outcome and last accepted outcome separately. It SHALL preserve prior current outcomes through unchanged reruns, including failed reruns, without deriving business success or review status from processing alone.

#### Scenario: Unchanged rerun fails
- **WHEN** a contract example has a current accepted auto-clearance and a failed rerun on unchanged inputs
- **THEN** processing is failed while freshness remains current and current outcome remains auto_cleared

### Requirement: Stale outcome and rejection precedence
A non-rejected case with stale accepted analysis SHALL expose a null current outcome, preserve the last accepted outcome, and prohibit closure. A never-analyzed case SHALL expose pending rather than a stale outcome. Rejection SHALL remain authoritative regardless of processing or freshness; stale SHALL NOT be a business outcome value.

#### Scenario: New evidence after clearance
- **WHEN** a contract example represents changed evidence after an accepted clearance
- **THEN** current outcome is null, previous clearance is historical, freshness is stale and closure is false

#### Scenario: Rejected case receives a late result
- **WHEN** a state example represents rejection followed by an old successful processing result
- **THEN** rejection remains the effective outcome and the example does not reopen the case

### Requirement: Check observations retain execution meaning
Check schemas SHALL distinguish execution state from completed result and issue category. A result SHALL exist exactly when execution is completed. Input, unsupported and processing issues SHALL NOT be treated as ordinary business discrepancies solely because a check failed or could not run.

#### Scenario: Incomplete and unsupported checks
- **WHEN** an example check is processing_failed or a completed compatibility check detects an unsupported unit
- **THEN** the incomplete check has no result, while the completed check can fail with an unsupported issue category

### Requirement: Distinct evidence identities
Business contracts SHALL distinguish occurrence/document/source-record UUIDs, source-provided identifiers and keys, content hashes and evaluation-only fixture identities. Source grouping SHALL be per document and source record key; hashes SHALL NOT merge separate occurrences. Runtime evidence schemas SHALL exclude answer labels, family/split metadata and generator seeds.

#### Scenario: Identical documents in separate ingestions
- **WHEN** two contract examples use identical hashes in separate occurrences
- **THEN** their application identities remain distinct and neither exposes fixture labels or expected outcomes

### Requirement: Versioned analysis metadata
Analysis metadata SHALL distinguish logical request identity, case input revision, batch context version, case concurrency version and schema/Business Pack/rule/graph versions. Evidence references SHALL carry source identities and source-location variants. Metadata SHALL NOT imply that a complete business graph or durable submission endpoint is implemented.

#### Scenario: Old analysis after correction
- **WHEN** an example analysis refers to an earlier input revision than the current case
- **THEN** the two revisions remain distinguishable without overwriting or conflating case concurrency and run identity

### Requirement: Scoped mutation retries
The planned intake contract SHALL scope idempotency by organization and intake scope. Same-key/same-payload retries SHALL reuse the occurrence identity; changed payload SHALL conflict. A distinct key SHALL represent a distinct ingestion even for identical bytes. Client organization/scope SHALL come from authorized server context, not an untrusted body claim.

#### Scenario: Repeat and changed upload
- **WHEN** examples repeat an intake key with the same content or reuse it with changed content
- **THEN** the first example reuses its occurrence and the second specifies conflict with no new ingestion

#### Scenario: Identical bytes with a new key
- **WHEN** a new intake key is used for byte-identical evidence
- **THEN** the contract represents a separate occurrence available for duplicate review

### Requirement: Optimistic concurrency and durable request retries
Mutation examples SHALL distinguish case-version conflicts from changed-payload idempotency conflicts. Workflow resubmission SHALL retain the logical request UUID and immutable input. Retry semantics SHALL NOT claim exactly-once execution, implement queueing, or make the synchronous diagnostic idempotent.

#### Scenario: Decision races a correction
- **WHEN** an example mutation has a new idempotency key but an outdated expected case version
- **THEN** its specified conflict is a version conflict, not a successful replay

### Requirement: Explicit fixture alignment handoff
Story 008 SHALL deliver a field/value mapping and executable contract examples for fixture alignment M2, M7 and M9. It SHALL distinguish proposed HTTP choices, storage support and recorded owner agreement. Publishing this mapping SHALL NOT automatically mark 016 complete or rewrite its owner decisions.

#### Scenario: Handoff to fixture story
- **WHEN** 008 is reviewed
- **THEN** reviewers can trace stale outcome, enum names, decimals, identifier exchange and intake retries to concrete schemas and examples, with any remaining owner review explicitly recorded

### Requirement: Ordered intake document mapping
When an intake returns an `IntakeOccurrence`, `document_ids` SHALL contain exactly one distinct document UUID per admitted submitted file, in submitted order. Submitted order SHALL be the order of the intake payload's ordered file list, the list over which payload equality is defined. Position `i` of `document_ids` SHALL identify the document created for the file at position `i` of that list.

#### Scenario: Multi-file intake
- **WHEN** an owner intake payload lists an invoice CSV, a receipt CSV, and a PDF, in that order, and all three are admitted
- **THEN** `document_ids` has three distinct UUIDs whose positions identify the CSV, the receipt CSV, and the PDF respectively

#### Scenario: Single-file intake
- **WHEN** an intake payload lists one admitted file
- **THEN** `document_ids` has exactly one UUID, identifying that file's document

### Requirement: Mapping scope is a fully admitted intake
The ordered mapping SHALL apply only to an intake in which every file in the payload's ordered list was admitted as a document of the occurrence. Partial admission SHALL be outside this component's guarantee: an implementation SHALL NOT return an `IntakeOccurrence` for an intake that admitted only some listed files. Whether such an intake fails or returns another result SHALL be defined by the owning intake story and a later contract release.

#### Scenario: One file cannot be admitted
- **WHEN** an intake payload lists three files and the implementation cannot admit one of them as a document
- **THEN** no `IntakeOccurrence` claiming this mapping is returned, and the release does not prescribe the alternative response

#### Scenario: Later document processing
- **WHEN** an admitted document is later quarantined or fails validation
- **THEN** it keeps its document UUID and its position in `document_ids`, and its processing state is reported separately

### Requirement: Admission is not validation
Successful intake admission SHALL establish document identity and the ordered mapping only. It SHALL NOT establish that a file passed scanning or validation, or that it may be parsed. Later quarantine or validation failure SHALL preserve the document's UUID and mapping position.

#### Scenario: Admitted file fails scanning
- **WHEN** an admitted PDF is quarantined by a later scan
- **THEN** the `IntakeOccurrence` mapping still lists its UUID at its original position, and the file is not treated as parseable evidence because it was admitted

### Requirement: Replay returns the identical mapping
A replay with the same authorized organization, intake scope, and idempotency key and an equal payload SHALL return the original occurrence UUID and an identical `document_ids` list, with the same UUIDs in the same order. Document processing after the original intake SHALL NOT change the replayed list. A changed file order SHALL remain a changed payload and conflict.

#### Scenario: Replay after a lost response
- **WHEN** a client retries an accepted three-file intake with the same scope, key, and payload because it did not receive the first response
- **THEN** the response has the original occurrence UUID and the same three document UUIDs in the same order, and no new document is created

#### Scenario: Reordered retry
- **WHEN** a retry uses the same scope and key but lists the same files in a different order
- **THEN** it returns 409 `idempotency_conflict`, and no new occurrence or document is created

### Requirement: Distinct entries for indistinguishable files
Files that share a file name or have identical bytes SHALL remain separate entries in the ordered file list and SHALL receive distinct document UUIDs. A file name or content hash SHALL NOT merge or reorder entries.

#### Scenario: Duplicate file names
- **WHEN** one intake payload lists two files both named `invoices.csv`
- **THEN** `document_ids` has two distinct UUIDs at the two files' positions

#### Scenario: Identical bytes
- **WHEN** one intake payload lists two byte-identical PDFs
- **THEN** `document_ids` has two distinct UUIDs, and both documents may report the same content hash

### Requirement: Reproducible mapping persistence
An intake implementation SHALL persist enough information to reproduce an occurrence's ordered document mapping on every replay. This contract SHALL NOT prescribe the storage mechanism.

#### Scenario: Replay served from stored state
- **WHEN** a replay arrives after the service has restarted
- **THEN** the implementation returns the identical ordered `document_ids` from persisted state rather than from document creation time or name order

### Requirement: CSV record numbering
`CsvLocation.record` SHALL be the 1-based number of the physical CSV record in the document, counting the header record as record 1. The first data row SHALL be record 2. A quoted field containing line breaks SHALL NOT start a new record. `column` SHALL name the header field.

#### Scenario: First data row
- **WHEN** a CSV document's header is record 1 and its first data row has `invoice_number` `INV-007`
- **THEN** a citation of that value uses `record` 2 and `column` `invoice_number`

#### Scenario: Header record cited for a data value
- **WHEN** a citation for data value `INV-007` uses `record` 1
- **THEN** semantic citation checks reject it, even though the location is schema-valid

#### Scenario: Multi-line quoted field
- **WHEN** a data row contains a quoted address spanning two lines
- **THEN** the next row is the next record number, not two records later

### Requirement: CSV cited text
For a CSV location, `text_raw` SHALL equal the cited field's value as parsed under RFC 4180: outer quotes removed, doubled quotes unescaped, and no trimming or other normalization.

#### Scenario: Quoted value
- **WHEN** the cited cell is `"14 Harbor Way, Unit 3"` in the CSV text
- **THEN** `text_raw` is `14 Harbor Way, Unit 3`

### Requirement: EML body citation offsets
For an EML body location, `start` and `end` SHALL be 0-based Unicode code-point offsets into the canonical body, start inclusive and end exclusive. The canonical body SHALL be the decoded body with CRLF and lone CR converted to LF and no other normalization. `text_raw` SHALL equal the canonical body from `start` to `end`.

#### Scenario: Body span
- **WHEN** the canonical body contains `$105.00` beginning at code point 61
- **THEN** the citation has `start` 61, `end` 68, and `text_raw` `$105.00`

### Requirement: EML header citation offsets
For an EML header location, `start` and `end` SHALL be 0-based Unicode code-point offsets into that header field's stored raw value, start inclusive and end exclusive. The stored raw value SHALL be the field value exactly as the email version persists it under its recorded normalization version, excluding the field name and colon. `text_raw` SHALL equal that slice. A whole-value citation SHALL use `start` 0 and `end` equal to the value's length.

#### Scenario: Whole header value
- **WHEN** the stored `Date` value is `Tue, 22 Sep 2026 09:14:00 -0400`
- **THEN** a whole-value citation has `header_name` `Date`, `start` 0, `end` 31, and `text_raw` equal to that value

#### Scenario: Partial header value
- **WHEN** a citation covers only `22 Sep 2026` within that stored value
- **THEN** its offsets are 5 and 16, and `text_raw` is `22 Sep 2026`

### Requirement: Repeated header fields
A header location identified by `header_name` alone SHALL be valid only when the message contains exactly one field with that name, compared case-insensitively. When a field is repeated, this release SHALL NOT support citing it by header location, and a producer SHALL NOT select any occurrence. It SHALL omit the header citation and report the ambiguity explicitly as a repeated-header finding.

#### Scenario: Repeated field
- **WHEN** a message has two `Subject` fields and a value from one of them is to be cited
- **THEN** no header location citation is emitted for `Subject`; the ambiguity is reported explicitly, never by citing the first or last field, and contract checks classify such a citation as a repeated-header ambiguity

#### Scenario: Unique field
- **WHEN** a message has exactly one `Message-ID` field
- **THEN** a header location with `header_name` `Message-ID` identifies it unambiguously
