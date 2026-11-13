# Proposal

## Why

[xSyncrAI-036](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-036--implement-case-list-and-detail-apis) needs persistent case reads for the review queue and workspace. Evidence intake exists, but no production case list/detail routes expose the stored business state and traceable analysis to authorized readers.

## What Changes

- Add organization-scoped case list and detail APIs with bounded pagination, status/type/supplier/batch filters and invoice/supplier/PO search.
- Expose invoice values, separate processing/freshness/outcome dimensions, revisions, accepted check results, evidence references and bounded history.
- Reuse current transaction-bound authorization and evidence access/provenance boundaries.
- Keep GETs free of business writes. Case creation and initial revision publication belong to 038's explicit Start analysis action; 036 uses synthetic persisted fixtures for acceptance before that producer exists.
- Publish additive versioned contracts and document empty, pending, stale, missing and unavailable states.

## Capabilities

### New Capabilities

- `case-inspection`: Authorized, bounded case collection and detail projections for the review queue and evidence-backed case workspace.

### Modified Capabilities

None. Existing business-state, evidence-storage and tenant-authorization requirements remain governing constraints.

## Impact

Backend routes/query modules, shared HTTP contract candidate and consumer snapshots, real PostgreSQL verification and backend API documentation. Reference [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [business contracts](../../../specs/business-api-contracts/spec.md), [storage](../../../specs/evidence-case-storage/spec.md), and mock [queue/detail flows](../../../../mocks/README.md). No workflow/model dependency, frontend implementation, case creation, corrections, decisions, dispatch or migrations against persistent developer data. Prerequisites 008/013/024/026 retain their existing review obligations.
