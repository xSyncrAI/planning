# evidence-case-storage Specification

## Purpose

Define the persistent evidence-to-case boundary so malformed, conflicting and unsupported inputs remain inspectable while typed business interpretations, provenance and scoped reviewer decisions remain auditable.

## Requirements

### Requirement: Occurrence identity and retries
The storage contract SHALL distinguish ingestion occurrence, document, source record, business identifier and content hash. A retry with the same scoped idempotency key and payload SHALL reuse the occurrence; a different payload SHALL conflict. Distinct ingestions SHALL remain distinct even when file bytes match.

#### Scenario: Identical invoice PDFs submitted separately
- **WHEN** two distinct ingestions contain byte-identical invoices
- **THEN** they retain separate document and source-record identities and remain available for duplicate detection

### Requirement: Raw evidence separate from interpretations
Raw source rows and values SHALL be preserved separately from typed invoice, supplier, PO-line and receipt-line interpretations. Conflicting rows and repeated source line numbers SHALL survive as reviewable findings. Missing values SHALL remain unknown, and unsupported values SHALL remain distinguishable from malformed values.

#### Scenario: Conflicting receipt quantity
- **WHEN** two source rows share a receipt key but report 30 and 35
- **THEN** both rows and their locations remain inspectable and neither quantity is silently selected for coverage

#### Scenario: Repeated invoice line number
- **WHEN** an invoice record contains two rows numbered 1
- **THEN** both raw rows remain available, a structural issue is recorded, and they are not silently summed or split into two invoices

### Requirement: Exact decimal values
Usable decimal values SHALL retain exact quantities at at most 3 meaningful decimal places, prices at 4 and stated money at 2, with documented finite ranges. Excess precision SHALL NOT be rounded into validity. Malformed or out-of-range inputs SHALL retain raw evidence and a classification rather than causing silent truncation or loss of the record.

#### Scenario: Meaningful excess precision
- **WHEN** quantity input is 40.0001
- **THEN** its raw text is retained, its usable quantity is unknown, and no write turns it into 40.000

#### Scenario: Trailing zeros and missing tax
- **WHEN** quantity is 40.0000 and tax is absent
- **THEN** quantity is valid as 40 and tax stays unknown rather than defaulting to zero

### Requirement: Source identity and typed relationships
Source identifiers SHALL remain separate from application UUIDs and compare exactly within a documented namespace. Logical supplier, PO-line and receipt-line keys SHALL support conflict review. Source-provided references SHALL remain separate from confirmed relationship identities, and invoice and PO lines SHALL retain item codes.

#### Scenario: Suspected duplicate invoice
- **WHEN** two source invoice records share confirmed supplier and invoice number
- **THEN** both cases can be stored without a business-key uniqueness failure

#### Scenario: Source supplier reference unconfirmed
- **WHEN** a source supplies a supplier identifier with multiple conflicting interpretations
- **THEN** the original reference is preserved without an automatically confirmed supplier link

### Requirement: Versioned provenance
Material fields and conclusions SHALL retain source identity, location, cited raw text, method, uncertainty where relevant, and revision or analysis context. Cited normalized text SHALL be stored separately. CSV record/column, PDF page and EML header or canonical-body offsets SHALL be representable; PDF boxes SHALL be optional.

#### Scenario: Reviewer corrects PO reference
- **WHEN** a reviewer changes an extracted PO reference using a document citation
- **THEN** old and new values, reviewer identity, evidence location and new revision remain inspectable

### Requirement: Stable issues and scoped resolutions
Issue identity SHALL remain stable across reruns for an unchanged semantic scope. Per-run detection observations SHALL remain separate from reviewer disposition. New candidates or materially changed evidence SHALL require renewed review; temporary uncertainty SHALL block applicability without deleting the historical resolution.

#### Scenario: Duplicate uncertainty clears
- **WHEN** uncertainty temporarily blocks an existing duplicate resolution and later clears with the same candidate scope
- **THEN** the original resolution can apply again without rewriting detection history or inventing a new decision

### Requirement: Atomic auditable decisions
Decisions SHALL preserve actor, authority basis, rationale, evidence, issue scope, expected case version and idempotency identity. Decision effects, case state/version and history SHALL commit atomically. Input and unsupported issues SHALL NOT be closed by business-exception resolution, and rejection SHALL preserve evidence.

#### Scenario: Resolve only price
- **WHEN** a reviewer resolves a price issue on a case with a quantity issue
- **THEN** only the price scope is resolved and the quantity issue remains open

#### Scenario: Stale or changed retry
- **WHEN** a new action uses a stale version or reuses an idempotency key with a different payload
- **THEN** it is rejected without partially committing a decision, case update or event

### Requirement: Safe evidence lifecycle
Document metadata SHALL distinguish staged, quarantined, validated, failed and finalized states, with generated storage keys and cleanup information. Database finalization SHALL NOT claim atomicity with filesystem writes, and unsafe or revoked intake SHALL NOT become usable evidence.

#### Scenario: Interrupted file write
- **WHEN** a file write fails before finalization
- **THEN** intake remains visibly incomplete and cleanup can identify abandoned storage without creating a usable document
