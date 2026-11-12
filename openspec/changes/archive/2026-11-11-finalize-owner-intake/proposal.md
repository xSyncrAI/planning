# Proposal

## Why

[xSyncrAI-027](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-027--finalize-intake-and-recover-partial-uploads) needs a durable boundary between staged evidence and a ready batch. Admission, validation, normalization and provenance already persist their own outcomes, but no owner finalization operation freezes the usable evidence set while preserving failed uploads and recoverable cleanup.

## What Changes

- Add an authorized, idempotent owner-batch finalization API and durable receipt; commit document promotion, batch readiness, selected/excluded membership and audit together.
- Require current security validation for every included document. Permit explicit exclusion of terminal security-failed files, retain their history and original upload mapping, and never silently skip files.
- Distinguish intake readiness from normalization/extraction progress and business outcomes; validated PDFs may finalize while extraction remains deferred.
- Close finalized batches to new admissions while preserving equal-payload upload replay and safe inspection.
- Reuse and verify explicit abandoned-attempt cleanup, visible failures and restart recovery rather than introducing startup deletion.
- Keep client submission finalization, case creation, analysis dispatch and frontend implementation outside this story.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `owner-evidence-intake`: finalization authority, explicit failed-file exclusion, frozen batch membership, retry receipts, safe inspection and closed-batch upload behavior.
- `evidence-case-storage`: atomic persistent finalization membership and audit without filesystem/database atomicity claims.

## Impact

Application API intake handlers, authorization-bound transactions, additive PostgreSQL application migration after `app_0011`, audit inspection allowlists, HTTP contracts and synthetic PostgreSQL acceptance harnesses. Reuse `backend/src/intake_cleanup.py` and private storage protections. Preserve validation, normalization, content access and provenance behavior for finalized documents.

Sources: [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [intake contract](../../../../backend/INTAKE.md), [mock walkthrough](../../../../mocks/README.md). Relevant mock flows are New batch, progress and Batches/Evidence Library; their fixed analysis results are simulations. Story 054 owns browser integration. Dependencies 022/023/026 remain In Review; proposal completion does not change their status.
