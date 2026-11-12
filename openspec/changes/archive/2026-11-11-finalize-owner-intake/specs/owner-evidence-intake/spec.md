# Spec Delta

## ADDED Requirements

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
