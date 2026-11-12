# Owner evidence intake delta

## ADDED Requirements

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
