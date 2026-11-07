# owner-evidence-intake Specification

## Purpose

Provide authenticated, organization-owned batches and recoverable private file admission for downstream evidence validation and normalization.

## Requirements

### Requirement: Authorized batch creation and inspection
The API SHALL create named batches and expose their persisted intake state within the selected authorized organization. Creator and organization SHALL derive from current server authority. Every mutation SHALL enforce owner business write permission, trusted Origin and session-bound CSRF; inspection SHALL enforce read permission.

#### Scenario: Owner creates a batch
- **WHEN** a verified current owner submits a valid batch name with valid browser protection
- **THEN** a persisted batch UUID, name, organization and staging state are returned and survive restart

#### Scenario: Viewer cannot create
- **WHEN** an organization viewer attempts batch creation or upload
- **THEN** the API returns 403 and creates no batch, reservation or file

### Requirement: Scoped denial precedes private storage access
Foreign and missing batches or intake objects SHALL yield indistinguishable 404 responses within an authorized organization before private storage access. Missing authority SHALL yield 401, forbidden membership SHALL yield 403, and unavailable authority storage SHALL yield 503. Upload-only and account-action credentials SHALL confer no owner intake authority.

#### Scenario: Foreign batch upload
- **WHEN** an A-authorized caller uploads to a B-owned or missing batch UUID
- **THEN** both requests return the same safe 404 without consuming file bodies into private storage or creating intake records

#### Scenario: Revocation during transfer
- **WHEN** authority is revoked after upload preflight but before admission authorization
- **THEN** admission is denied and transferred bytes remain unusable and eligible for cleanup

### Requirement: Ordered whole-request admission
An upload SHALL accept a nonempty ordered file list and admit all listed files together. Only a fully admitted request SHALL return `IntakeOccurrence`, with one distinct document UUID per file in submitted order. Failed or interrupted staging SHALL return no successful partial occurrence and SHALL leave no subset usable as evidence.

#### Scenario: Second file cannot be stored
- **WHEN** storage fails after the first of three listed files is written
- **THEN** the request fails, no successful occurrence mapping is returned, and all attempt files are tracked for cleanup

#### Scenario: Indistinguishable entries
- **WHEN** two files have identical names and bytes
- **THEN** successful admission assigns two distinct document UUIDs in their submitted positions

### Requirement: Bounded private staging
Uploads SHALL use generated private storage keys independent of caller paths, and SHALL bound streamed bytes, multipart overhead, file count and transfer duration. The initial admission envelope SHALL accept declared PDF, CSV, TXT and EML files only, with at most 10 files, 10 MB per file and 50 MB of file bytes per request. These checks SHALL NOT assert detected type or scan safety.

#### Scenario: Oversized unknown-length upload
- **WHEN** a chunked upload crosses the configured byte bound without a Content-Length header
- **THEN** the API stops transfer, returns 413 and retains cleanup information without admitting files

#### Scenario: Hostile filename
- **WHEN** a caller supplies path traversal as a filename
- **THEN** it cannot influence storage location, and no write escapes private quarantine

### Requirement: Admission does not validate evidence
Newly admitted documents SHALL remain staged and unavailable to parsing, preview, analysis and public static serving. Later validation failure SHALL preserve document identity and mapping position. Intake inspection SHALL distinguish pending transfer, admitted staging, failure and cleanup status without reporting reconciliation success.

#### Scenario: Supported extension with unsafe bytes
- **WHEN** a file declared as PDF is admitted before scanning is available
- **THEN** it remains unvalidated and cannot be previewed, parsed or dispatched for analysis

### Requirement: Persistent retry identity and payload equality
Idempotency SHALL be scoped by authorized organization, owner batch and key. Equal payload retries SHALL return the original occurrence and ordered document IDs after restart; changed content, metadata or order SHALL yield 409 `idempotency_conflict`. Server-computed hashes and lengths SHALL establish byte identity. A different key SHALL create a distinct ingestion even for identical bytes.

#### Scenario: Lost response and subsequent validation
- **WHEN** an admitted upload is retried with equal payload after restart and a later document failure
- **THEN** the original occurrence and identical document order are returned without new documents or modification of their validation state

#### Scenario: Changed order
- **WHEN** the same key is reused with the same files in another order
- **THEN** the API returns 409 `idempotency_conflict` and preserves the original admission

### Requirement: Concurrent and unfinished upload attempts
Concurrent requests for one retry identity SHALL create at most one admitted occurrence. An active attempt SHALL produce a safe retryable in-progress conflict for competing requests. Expired attempts SHALL become visible failures and eligible for cleanup. Retrying a terminal failed attempt SHALL preserve that failure; a new admission attempt SHALL require a new key.

#### Scenario: Concurrent first uploads
- **WHEN** two requests race for one organization, batch and key
- **THEN** one reserves the operation and the other receives 409 `intake_in_progress`, with no duplicate admission

#### Scenario: Process dies before admission
- **WHEN** a transfer process dies and its bounded attempt lifetime expires
- **THEN** recovery marks it failed, inspection shows the failure, and its reserved key cannot silently become a new occurrence

### Requirement: Recoverable writes and cleanup
Every file write SHALL follow a committed authorized database reservation. File and database steps SHALL be recoverable without claiming atomicity across them. Cleanup SHALL remove only expired, non-admitted attempt files beneath verified private roots, exclude live writers, preserve admitted evidence and report safe outcomes. Cleanup failures SHALL remain visible and retryable.

#### Scenario: Bytes complete but admission commit fails
- **WHEN** all bytes are durable but admission cannot commit
- **THEN** the attempt remains non-admitted, its files cannot be used, and recovery can remove them without deleting another occurrence

#### Scenario: Cleanup races a live transfer
- **WHEN** cleanup runs while an unexpired writer owns an attempt
- **THEN** it leaves that attempt's files intact

### Requirement: Safe inspectable intake responses
Batch inspection SHALL expose scoped occurrence/attempt status, ordered admitted document metadata and safe failure codes. It SHALL NOT expose filesystem paths, storage keys, credentials or file contents. Errors and successes SHALL be correlated and no-store; logs SHALL exclude uploaded contents and secret material.

#### Scenario: Failed transfer inspected later
- **WHEN** an authorized reader inspects a batch after a failed upload and API restart
- **THEN** failure and cleanup status remain visible without private paths or an invented successful document mapping
