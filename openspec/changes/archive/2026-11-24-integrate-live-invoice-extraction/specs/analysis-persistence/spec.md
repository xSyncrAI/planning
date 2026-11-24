## MODIFIED Requirements

### Requirement: Processing-ready finalized evidence
Start SHALL use only immutable finalized included membership with current security authority and supported completed normalization/extraction or supported PDF structural preparation with an approved live extraction configuration. Pending, failed or unsupported required interpretation SHALL block the whole command with explicit safe readiness feedback. Missing business fields and structural findings within supported interpretations SHALL remain reviewable rather than fabricated or silently discarded.

#### Scenario: PDF awaits extraction
- **WHEN** a finalized batch contains an included invoice PDF without supported completed extraction or supported structural preparation and approved live configuration
- **THEN** start returns batch_not_ready with no partial cases or requests

#### Scenario: Unsupported or incomplete evidence
- **WHEN** included evidence has failed normalization or an unsupported interpretation profile
- **THEN** the batch remains inspectable and start fails without silently omitting that evidence

#### Scenario: Missing tax and repeated line numbers
- **WHEN** a supported normalized invoice has missing tax or repeated source line numbers
- **THEN** publication preserves unknown tax and all attributable lines and findings without rounding, summing or inventing values

### Requirement: Initial case publication from evidence
Initial start SHALL publish exactly one case per supported normalized invoice source identity or prepared PDF document occurrence, with stable line identities, immutable initial field interpretations (unknown for unextracted PDF business fields), source provenance and complete effective evidence membership. Identical bytes and business identifiers SHALL NOT merge distinct source occurrences. Reads, normalization and finalization SHALL NOT publish these cases.

#### Scenario: Two occurrences of the same invoice
- **WHEN** two finalized supported invoice records have identical business identifiers or document hashes
- **THEN** both retain separate cases and source identities for later duplicate analysis

#### Scenario: Retry inspects initial membership
- **WHEN** a start is replayed and its cases are read
- **THEN** their original case, revision, line and effective membership identities remain unchanged

#### Scenario: Prepared PDF before live extraction
- **WHEN** an owner starts a finalized supported PDF batch with approved live configuration
- **THEN** publication atomically creates stable pending case/technical-line identities and requests without claiming extracted fields, successful checks or clearance

#### Scenario: Identical PDFs uploaded separately
- **WHEN** two admitted PDF documents have identical bytes or printed invoice numbers
- **THEN** each occurrence retains its own case and lines and remains represented in duplicate detection

### Requirement: Owner browser analysis start
The owner batch page SHALL submit the released analysis command with current version/configuration and CSRF authority, retain command identity across uncertain retries, and display actual readiness, queued and error state. It SHALL NOT invent completion, imported checks or business outcomes.

#### Scenario: CSV owner batch starts
- **WHEN** an authorized owner starts a finalized supported CSV invoice/reference batch
- **THEN** the browser displays its committed submission identity and queued state and cases are readable from persisted publication

#### Scenario: Deferred PDF blocks browser start
- **WHEN** included PDF evidence lacks supported structural preparation or approved live configuration
- **THEN** the browser shows the server readiness blocker without silently excluding evidence or claiming analysis completion

#### Scenario: Refresh after a lost successful response
- **WHEN** start commits but its response is lost and the owner refreshes the batch page
- **THEN** the browser recovers the durable submission through authorized server inspection and offers its persisted cases without creating another start

#### Scenario: Uncertain command remains unconfirmed
- **WHEN** no committed receipt is yet visible after refresh and an exact uncertain command is retained
- **THEN** an explicit retry uses its original key and payload with fresh CSRF rather than creating a new command or rebinding configuration

#### Scenario: Identity changes during recovery
- **WHEN** the owner signs out or changes user or organization during recovery
- **THEN** retained command state is cleared and late responses cannot repopulate the new context

#### Scenario: Single action starts PDF processing
- **WHEN** an owner starts a prepared supported PDF batch
- **THEN** the existing Start analysis action returns a durable queued receipt without requiring a separate Extract action or waiting for a provider response

## ADDED Requirements

### Requirement: Immutable PDF extraction configuration and transport
New PDF requests SHALL freeze extraction mode, model, parser/prompt/schema versions, evidence/preparation fingerprints and finite call/time/spend limits under server authority. Versioned transport SHALL carry bounded immutable authorized evidence without paths or secrets. Historical transports and snapshots SHALL remain unchanged; unsupported capability SHALL fail explicitly.

#### Scenario: Public configuration injection
- **WHEN** a browser attempts to set a model, credential, provider budget or extraction result in Start analysis
- **THEN** the command rejects these fields without dispatch and uses only approved server configuration

#### Scenario: Evidence revoked before hydration
- **WHEN** included PDF evidence loses current security or organization authority before dispatch
- **THEN** hydration fails safely without releasing its content to workflow execution

#### Scenario: Historical replay
- **WHEN** a historical CSV/EML request is retried after PDF support is enabled
- **THEN** its original transport, configuration, bytes and execution semantics remain unchanged

### Requirement: Shared immutable document extraction
A logical extraction SHALL be scoped to organization, document occurrence, byte/preparation identity and extraction configuration. Concurrent target jobs SHALL reuse one fenced durable record and completed output. Automatic recovery and ordinary case reruns SHALL NOT repeat completed extraction; uncertain dispatched calls SHALL retain reservations and SHALL NOT be silently redispatched.

#### Scenario: Several cases share the frozen batch
- **WHEN** concurrent target jobs need the same PDF extraction
- **THEN** one logical extraction owns provider dispatch and all jobs reuse its immutable validated record

#### Scenario: Crash after provider dispatch
- **WHEN** a process dies after dispatch but before recording a response
- **THEN** recovery exposes indeterminate extraction, retains the reserved cost and does not automatically spend again for that dispatch

### Requirement: Guarded PDF interpretation and outcome import
Import SHALL independently replay recorded extraction against frozen sources without provider calls, preserve original values separately from effective corrections and retain stable technical identities. Current-authority, request, revision and context guards SHALL fence publication. Current interpretation and accepted outcome SHALL become visible atomically and idempotently; failures SHALL NOT leave partial business updates.

#### Scenario: Correction races live completion
- **WHEN** an owner corrects a PDF field after its request was frozen and the old extraction result arrives
- **THEN** old output remains historical and cannot replace the correction or publish a current outcome

#### Scenario: Repeated result or failed import
- **WHEN** import is repeated or fails midway
- **THEN** it creates no duplicate revision/history effects and exposes no partially accepted interpretation or outcome

#### Scenario: Unknown fields remain unknown
- **WHEN** a valid recorded extraction lacks a required value or marks it uncertain
- **THEN** imported inspection preserves its blocker and no current auto-clear outcome is accepted

### Requirement: Owner-authorized transient extraction retry
An explicit owner rerun SHALL permit a new attempt generation after known transient extraction failure only within remaining batch/run allowances. Durable retries SHALL retain the original generation. Successful extraction SHALL be reused; permanent failures and indeterminate dispatched calls SHALL NOT be reopened by ordinary reruns. Prior failures and reservations SHALL remain immutable.

#### Scenario: Provider recovers after exhausted transient attempts
- **WHEN** an owner explicitly reruns a case whose PDF extraction previously failed transiently and authorized budget remains
- **THEN** one new bounded attempt generation is shared by the new submission's target jobs without resetting aggregate reservations

#### Scenario: Uncertain dispatched call
- **WHEN** an ordinary owner rerun encounters a PDF extraction with an indeterminate dispatched call
- **THEN** it reports that explicit recovery is required and sends no new provider call
