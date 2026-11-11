# evidence-content-access Specification

## Purpose

Provide organization-authorized access to original validated evidence without exposing private storage or permitting unsafe browser interpretation.

## Requirements

### Requirement: Scoped document content retrieval
The application API SHALL expose GET /api/v1/organizations/{organization_id}/documents/{document_id}/content using current owner-session read authority. Active owner, reviewer and viewer memberships SHALL permit access only within the selected organization. Client-supplied paths, storage keys, roles and media types SHALL confer no retrieval authority.

#### Scenario: Each permitted read role
- **WHEN** a currently authenticated owner, reviewer or viewer requests validated evidence in their authorized organization
- **THEN** the API returns that document's original verified bytes without changing business state

#### Scenario: Wrong credential class
- **WHEN** upload-only, pre-login or account-action credentials are supplied instead of a valid owner session
- **THEN** retrieval returns 401 without opening private evidence

### Requirement: Safe ordered denial
Authorization SHALL precede document lookup and private storage access. Invalid sessions SHALL yield 401, forbidden organization membership or role SHALL yield 403, and foreign or missing document UUIDs SHALL yield indistinguishable 404 not_found responses before storage access. Unavailable authority storage SHALL yield 503. Errors SHALL be correlated, no-store and free of private paths, keys and contents.

#### Scenario: Foreign versus missing document
- **WHEN** a caller authorized for A requests a B-owned document or an absent document UUID under A
- **THEN** both responses have the same 404 error shape apart from correlation identifiers and neither opens private storage

#### Scenario: Authorization dependency unavailable
- **WHEN** authorization storage cannot establish current permission
- **THEN** retrieval returns a safe 503 without opening the document

### Requirement: Security validation gates retrieval
Only admitted documents in validated or finalized state with succeeded current-policy validation, matching attested hash and a supported detected profile SHALL be retrievable. Other scoped documents SHALL yield 409 evidence_unavailable without file bytes. Normalization findings, failure, pending work or deferred extraction SHALL NOT independently deny retrieval of security-validated originals.

#### Scenario: Unsafe or unfinished evidence
- **WHEN** a document is staged, quarantined, failed, awaiting validation, or lacks a current matching attestation
- **THEN** retrieval returns 409 evidence_unavailable without opening its bytes

#### Scenario: Normalization is independent
- **WHEN** validated CSV has invalid mappings, TXT is unsupported by normalization, or PDF extraction is deferred
- **THEN** the original evidence remains retrievable under the same authorization and security checks

### Requirement: Integrity before response
Retrieval SHALL verify attributable regular-file storage, bounded size and attested hash before emitting any evidence bytes. The response SHALL use a completed immutable byte snapshot, with all original-reader integrity checks successful before success begins. Missing, changed, symlinked or otherwise inconsistent storage SHALL yield a safe 503 without evidence bytes.

#### Scenario: File changes during preparation
- **WHEN** a stored file changes while a response snapshot is prepared
- **THEN** verification rejects the request before any content response begins

#### Scenario: Symlink or absent file
- **WHEN** an otherwise authorized validated document resolves to a symlink or missing private file
- **THEN** the API returns safe 503 and exposes neither content nor a private path

### Requirement: Source-specific safe representations
The validated detected profile SHALL determine Content-Type and Content-Disposition: PDF uses application/pdf inline; TXT and EML use text/plain with UTF-8 inline; CSV uses text/csv with UTF-8 attachment. Returned bytes SHALL remain the original evidence, including EML headers. Responses SHALL include no-store and X-Content-Type-Options: nosniff and SHALL NOT render email as active HTML.

#### Scenario: Plain-text email includes markup
- **WHEN** a validated EML contains HTML-looking text in its plain-text body
- **THEN** original headers and body are returned as text/plain and no HTML representation is produced

#### Scenario: PDF and CSV response policy
- **WHEN** an authorized caller retrieves validated PDF or CSV
- **THEN** PDF is inline application/pdf, CSV is an attachment with text/csv, and both include no-store and nosniff

### Requirement: Header-safe filenames and private metadata
Response filenames SHALL be safe basenames with profile-appropriate extensions, bounded header length, an ASCII fallback and correctly encoded Unicode where retained. Caller filenames SHALL NOT inject response headers or choose storage locations. Responses and logs SHALL omit storage keys, paths, credentials and evidence contents except for the authorized content body itself.

#### Scenario: Hostile filename
- **WHEN** admitted metadata includes traversal, separators, quotes, CR/LF, controls or Unicode in a filename
- **THEN** Content-Disposition remains a single valid safe header and no path or injected header is exposed

### Requirement: Bounded retrieval lifecycle
Retrieval SHALL enforce the existing 10,000,000-byte per-file limit, bounded concurrent preparation and a finite preparation deadline. Capacity exhaustion SHALL fail safely with 503 rather than queue without bound. Database authority and storage-reader ownership SHALL end before client delivery; disconnects and failures SHALL release preparation resources.

#### Scenario: Concurrent slow clients
- **WHEN** simultaneous retrievals exceed preparation capacity or clients consume responses slowly
- **THEN** excess preparations fail safely and slow clients do not retain database transactions or original-file reader locks

### Requirement: Revocation and reset ordering
Retrieval SHALL authorize and prepare evidence under transaction-bound authority. Revocation effective before authorization SHALL deny access; overlapping authorized preparation SHALL complete before revocation takes effect or be denied. Reset SHALL exclude live original-file readers. Once an authorized verified snapshot is prepared, delivery SHALL NOT require continued access to the original file.

#### Scenario: Membership revoked before authorization
- **WHEN** membership revocation commits before the retrieval authority check
- **THEN** retrieval is denied despite earlier request preflight

#### Scenario: Reset overlaps reading
- **WHEN** reset races an active original-file read
- **THEN** existing storage ownership prevents removal during the read, and no partial or unverified response is produced

### Requirement: Full-response contract
Successful GET SHALL return 200 with complete original bytes and their exact Content-Length. Range and conditional request headers SHALL NOT bypass authorization or verification and SHALL return the same full 200 response rather than partial content or 304. This capability SHALL grant no workflow service authority, public static access, evidence mutation or payment authorization.

#### Scenario: Range or conditional request
- **WHEN** an authorized caller sends Range, If-None-Match or If-Modified-Since for a retrievable document
- **THEN** the API performs all checks and returns the complete 200 body with no cache validator or partial-content response
