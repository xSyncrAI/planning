# Proposal

## Why

[xSyncrAI-025](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-025--serve-scoped-evidence-safely) needs a real authorized evidence-content endpoint: current intake exposes metadata and internal validated readers, but no HTTP file retrieval. This enables later evidence-library and case-review experiences without exposing private storage or unsafe uploads.

## What Changes

- Add organization-scoped document content retrieval using current owner-session read authority, allowing owner, reviewer and viewer roles as confirmed during exploration.
- Deny foreign/missing resources before storage access and require current successful security validation plus verified byte identity before sending any content.
- Return PDF inline, TXT/EML as inert plain text and CSV as an attachment, with safe filenames, explicit media types, no-store and nosniff headers.
- Bound retrieval resources and define revocation/reset ordering; normalization failure or deferred extraction does not invalidate safe original evidence.
- Publish the endpoint contract and verify real session/database/storage integration. UI pages, provenance auditing (026), intake finalization (027), and workflow service evidence access remain separate stories.

## Capabilities

### New Capabilities

- `evidence-content-access`: Authorized retrieval of validated original evidence with bounded integrity verification and safe HTTP representation.

### Modified Capabilities

None. Existing tenant authorization, validation and intake requirements remain applicable without alteration.

## Impact

Backend owner routing, validated private storage reading, response construction, focused tests and disposable PostgreSQL/Compose acceptance; HTTP contract publication and consumer snapshots; backend intake/authorization and architecture contract documentation as needed. Existing migrations remain immutable; any required narrow database privilege change must use a new migration. No frontend UI, workflow worker, evaluation data, business decision or payment authority is added.

Experience references: [Evidence Library and Source evidence tabs](../../../../mocks/index.html), [mock walkthrough](../../../../mocks/README.md). Architectural boundaries: [application-owned evidence serving](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [secure intake](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md). Prerequisites 013/023/024 are delivered foundations with In Review status; this proposal does not complete their remaining acceptance obligations.
