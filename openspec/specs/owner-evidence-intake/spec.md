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

### Requirement: Authorized explicit finalization
The API SHALL expose POST /api/v1/organizations/{organization_id}/batches/{batch_id}/finalize with current business write authority, trusted Origin and session CSRF. Input SHALL require an idempotency key, a nonempty unique included document set and an explicit unique excluded document set. Denials SHALL preserve existing 401/403/404/503 behavior and disclose no private storage metadata.

#### Scenario: Authorized writer
- **WHEN** a current owner or reviewer submits a valid finalization request
- **THEN** the API checks the selected organization and batch under current transaction-bound authority before committing any finalization

#### Scenario: Forbidden or foreign resource
- **WHEN** a viewer, upload-only caller or foreign-batch selector attempts finalization
- **THEN** the API denies the operation under existing authority rules and foreign and missing resources remain indistinguishable

### Requirement: Complete explicit document disposition
Included and excluded sets SHALL be disjoint and together cover every admitted document of the batch at commit. Included documents SHALL have current successful security validation matching their hash, size and policy. Only terminal security-failed documents SHALL be excludable. Empty batches, pending validation, omitted documents and active initial transfers SHALL block readiness without partial promotion.

#### Scenario: Mixed valid and rejected evidence
- **WHEN** a batch contains two validated documents and one terminal security-failed document explicitly excluded by the writer
- **THEN** only the two included documents finalize and the failed document and its history remain retained outside ready evidence membership

#### Scenario: Pending or silently omitted file
- **WHEN** any admitted document is pending validation, omitted, included without current validation or excluded despite successful validation
- **THEN** finalization conflicts without changing document or batch state

#### Scenario: Admission races finalization
- **WHEN** a new transfer is reserved or admitted concurrently with finalization
- **THEN** either finalization observes it and refuses an incomplete disposition, or the closed batch refuses new admission

### Requirement: Durable finalization retries
Finalization retry identity SHALL be scoped by organization, batch and key independently of upload keys. Equal canonical included/excluded sets SHALL replay the same committed receipt after restart, without duplicate transitions or events. Changed sets with the same key SHALL return 409 idempotency_conflict. A different key for an already finalized batch SHALL return 409 batch_closed. Every replay SHALL reauthorize current access.

#### Scenario: Lost response
- **WHEN** a committed finalization response is lost and its request is retried with the same key and sets in another order
- **THEN** the original receipt and commit timestamp are returned without a new audit event

#### Scenario: Changed retry or revoked actor
- **WHEN** a key is reused with changed membership or the retrying actor no longer has write authority
- **THEN** the operation conflicts or is denied respectively without exposing an unauthorized receipt

### Requirement: Frozen intake and compatible upload replay
Successful finalization SHALL freeze ready evidence membership and close the batch to new upload identities. Equal-payload replay of existing admitted uploads SHALL remain available under current authority with the original occurrence and ordered mapping, including excluded files. Changed-payload replay SHALL still conflict. Active replay attempts SHALL NOT change membership or prevent finalization.

#### Scenario: Upload after readiness
- **WHEN** a writer uses a new upload key for a finalized batch
- **THEN** the API returns 409 batch_closed before staging new bytes

#### Scenario: Old upload replay after exclusion
- **WHEN** an admitted upload containing a later excluded file is replayed with equal payload after finalization
- **THEN** its original complete ordered mapping is returned without re-admitting or promoting any document

### Requirement: Honest readiness and inspectable recovery
Inspection SHALL expose finalization receipt identity, included/excluded document IDs, actor and commit time with safe failure and cleanup states. Ready SHALL mean intake finalized only; it SHALL NOT imply normalization success, extracted fields, cases, analysis, clearance or payment authority. Existing explicit expired-attempt cleanup SHALL preserve all admitted documents, including exclusions, and remain safely repeatable after interruption.

#### Scenario: Deferred PDF and unsupported TXT
- **WHEN** security-validated PDF and TXT documents finalize while normalization reports deferred extraction or unsupported layout
- **THEN** intake can be ready and those independent processing limitations remain visible without invented business outcomes

#### Scenario: Cleanup interrupted after removal
- **WHEN** expired non-admitted files are removed but cleanup metadata fails to commit
- **THEN** rerunning explicit authorized cleanup safely records the missing files as removed while retaining staging failure history and admitted evidence

### Requirement: Authorized bounded collection inspection
GET /api/v1/organizations/{organization_id}/batches and GET /api/v1/organizations/{organization_id}/documents SHALL return persisted scoped collections under current read authority. Owners, reviewers and viewers SHALL read; invalid sessions SHALL yield 401, forbidden membership 403 and unavailable authority 503. Responses SHALL be correlated and no-store and SHALL omit contents, paths, storage keys and credentials.

#### Scenario: Tenant and role boundaries
- **WHEN** an authorized reader requests either collection under their organization
- **THEN** only that organization's records are returned, including after API restart, and neither upload-only credentials nor another organization's membership grants access

#### Scenario: Unavailable authorization
- **WHEN** current read authority cannot be established
- **THEN** the request fails safely without returning any collection records

### Requirement: Stable bounded pagination and batch filtering
Collections SHALL accept limit from 1 to 100 (default 25) and an opaque continuation cursor, returning items and nullable next_cursor in descending creation-time/UUID order. Document listing SHALL accept optional batch_id; foreign and missing batch selectors SHALL both yield 404. Invalid cursors or parameters SHALL yield 422. Cursor scope SHALL bind collection, organization and filter; cross-request snapshot isolation is not promised.

#### Scenario: Continue a collection
- **WHEN** a reader follows next_cursor with the same collection and filter
- **THEN** the page uses the last creation-time/UUID boundary without offset-based duplicate traversal of unchanged records

#### Scenario: Changed cursor scope
- **WHEN** a cursor is malformed or reused for another organization, collection or batch filter
- **THEN** the request returns a safe 422 and discloses no records from the previous scope

#### Scenario: Foreign batch filter
- **WHEN** a document list is filtered by a foreign or nonexistent batch UUID
- **THEN** both return indistinguishable scoped 404 responses

### Requirement: Safe persisted collection metadata
Batch rows SHALL expose ID, organization ID, name, state and creation time. Document rows SHALL expose admitted document identity, batch ID/name, occurrence ID, submitted ordinal, filename, declared media type, byte count, creation time, document state, safe failure code, validation and normalization summaries, and finalization disposition. Collection metadata SHALL NOT confer content authority or report business outcomes.

#### Scenario: Failed excluded document
- **WHEN** a finalized batch contains a terminal security-failed excluded document
- **THEN** the library retains its identity and failed/excluded disposition without enabling content access

#### Scenario: Unadmitted transfer
- **WHEN** a transfer failed before admission
- **THEN** it is absent from document listing while batch inspection continues to expose its attempt and cleanup history

#### Scenario: Validated but unfinalized original
- **WHEN** a document has passed security validation but its batch is still staging
- **THEN** the library reports unfinalized disposition and independent normalization status without suppressing content eligibility solely for lack of finalization
