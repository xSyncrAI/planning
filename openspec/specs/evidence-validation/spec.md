# evidence-validation Specification

## Purpose

Provide a recoverable security gate between private evidence admission and downstream parsing, preserving document identity and observable per-file outcomes.

## Requirements

### Requirement: Automatic durable validation
The application SHALL automatically discover admitted pending documents, persist per-document work and resume after restart. Claims SHALL expire and fence stale completions. Scanning and structural checks SHALL run outside upload requests and database transactions. Unadmitted transfers SHALL never become validation work.

#### Scenario: Process stops after claiming
- **WHEN** a validator stops before completing a claimed document
- **THEN** another validator can reclaim it after lease expiry and the obsolete claim cannot publish an outcome

#### Scenario: Concurrent discovery
- **WHEN** two validators discover the same admitted document
- **THEN** only the current claim can commit its outcome, without duplicate document identities or conflicting final results

### Requirement: Scan before interpretation
Every candidate SHALL receive a successful malware scan before structural parsing or downstream interpretation. Detection, unavailable signatures, malformed scanner responses, timeout or scanner resource-limit errors SHALL never count as clean. Scanner I/O SHALL have bounded bytes and absolute duration.

#### Scenario: Harmless antivirus test
- **WHEN** a staged file contains the standard harmless antivirus test fixture
- **THEN** it fails with a safe malware reason and no structural parser is invoked

#### Scenario: Scanner unavailable
- **WHEN** the scanner is unavailable or cannot establish a clean result
- **THEN** the document remains unavailable, inspection reports a retryable infrastructure reason, and validation retries automatically with bounded backoff

### Requirement: Content matches the supported profile
After a clean scan, validation SHALL check detected content against PDF, CSV, TXT or EML declarations using bounded format-aware checks. Extension or caller MIME alone SHALL NOT establish type. Ambiguous plain text SHALL use the declared profile only after satisfying that profile. Binary disguises and mismatches SHALL fail with safe reasons.

#### Scenario: Executable declared as PDF
- **WHEN** executable bytes are admitted with a PDF name and declaration
- **THEN** validation rejects them as a content mismatch without making them usable

#### Scenario: Plain-text ambiguity
- **WHEN** UTF-8 text could be either TXT or CSV
- **THEN** its declared profile determines the bounded checks and detected-profile result without claiming a unique magic signature

### Requirement: Bounded structural safety
Validation SHALL reject malformed, encrypted or active-content PDFs and unsupported email structures. Supported email SHALL be single-part UTF-8 plain text without attachments or HTML. Text SHALL be valid UTF-8 without NUL; CSV SHALL satisfy bounded structural checks without business mappings. Resource exhaustion SHALL fail safely; content SHALL never execute or fetch remote resources.

#### Scenario: Unsafe document features
- **WHEN** a clean-scanned PDF contains embedded files or actions, or an EML contains HTML or attachments
- **THEN** it fails with an unsupported or unsafe-content reason without rendering or extracting business fields

#### Scenario: Parser resource bound
- **WHEN** structural validation exceeds its documented time, memory or expansion bound
- **THEN** its isolated work is stopped and the document remains unusable with a safe resource-limit reason

### Requirement: Immutable validation identity
Validation SHALL read only attributable private regular files and verify recorded size and hash. A clean outcome SHALL be bound to those bytes and policy version. Symlinks, missing or changed bytes SHALL prevent success. Downstream access SHALL recheck the validated identity before use; physical relocation SHALL NOT be required for validation.

#### Scenario: Stored bytes changed
- **WHEN** bytes change after admission or before downstream access
- **THEN** the document cannot be consumed under its previous validation result

### Requirement: Per-file outcome and stable admission
Validation SHALL preserve occurrence UUID, document UUID, submitted position and replay mapping. One failed document SHALL NOT undo admission or erase another document's outcome. Only successful security validation SHALL set validated; it SHALL NOT imply normalization, finalization, batch readiness, analysis or business clearance.

#### Scenario: Mixed outcome upload
- **WHEN** one of three admitted documents fails validation
- **THEN** all three identities remain inspectable in original order, safe siblings can validate, and replay returns the original mapping

### Requirement: Scoped safe validation inspection
Authorized batch inspection SHALL expose pending, running, `retry_wait`, succeeded or failed validation status, safe reason, detected profile and policy version when available. It SHALL retain existing organization denial behavior and omit paths, scanner signatures, contents and credentials. Infrastructure failures SHALL remain distinguishable from terminal content failures.

#### Scenario: Restart after failure
- **WHEN** an authorized reader inspects a batch after a failed validation and API restart
- **THEN** the persisted per-file reason remains visible with no private storage details

### Requirement: Narrow authority and lifecycle containment
Validation SHALL use explicit service authority limited to admitted work and audited outcome changes, without owner-session replay or administrative credentials. Disabled intake authority or reset fencing SHALL prevent publication. Cleanup and reset SHALL exclude live validation file readers; validation SHALL never delete admitted evidence or alter retry fingerprints.

#### Scenario: Reset races scanning
- **WHEN** reset fences the database while a validation scan is in progress
- **THEN** the stale validator cannot publish and reset waits for or stops its owned readers before removing attributable files

### Requirement: Preserve admission resource limits
Owner admission SHALL retain the existing streaming limits of ten files, 10,000,000 bytes per file and 50,000,000 aggregate file bytes. Validation SHALL recheck persisted bounds and fail closed for inconsistent metadata or bytes without weakening multipart or transfer limits.

#### Scenario: Oversized chunked upload
- **WHEN** a request without Content-Length crosses an existing admission bound
- **THEN** admission stops with 413 and no successful occurrence or validation work is created
