# Proposal

## Why

xSyncrAI-037 needs an attributable way to repair invoice interpretations and evidence relationships without rewriting original evidence or leaving old analysis apparently current. The existing case inspection and evidence-access APIs provide the read and security foundation, but no correction command exists.

## What Changes

- Add an owner-only, organization-scoped atomic command for allowlisted invoice-header and existing-line corrections and explicit evidence-link changes.
- Require expected case version, idempotency identity, rationale and evidence-backed provenance; validate replacements with exact domain rules.
- Append immutable revisions, correction records and revision-specific evidence membership, preserving candidates, superseded relationships and original values.
- Increment input/concurrency versions on material changes and advance shared batch context, invalidating accepted analysis on all non-rejected batch cases; identical retries and no-op commands create no extra revisions.
- Expose bounded correction/revision history and effective links through additive versioned contracts. Reject edits to rejected cases; retain ambiguous relationships as unresolved.

## Capabilities

### New Capabilities

- `case-corrections`: Authorized, validated and auditable case corrections, immutable effective evidence relationships, concurrency/retry behavior and freshness transitions.

### Modified Capabilities

None. Existing case-inspection, evidence-case-storage and analysis-persistence requirements remain authoritative; this capability supplies their correction boundary without changing their guarantees.

## Impact

Story: [xSyncrAI-037](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-037--implement-validated-corrections-and-evidence-links), dependent on 025 and 036 (both In Review). Sources: [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [data model](../../../../docs/architecture/xSyncrAI-PostgreSQL-Data-Model.md), [HTTP conventions](../../../../docs/architecture/xSyncrAI-HTTP-Contracts.md), and mock correction/history flow in [walkthrough](../../../../mocks/README.md).

Affected implementation areas: backend case routes/models/services, narrow database write capabilities and forward migration, case inspection projections, contract snapshots and disposable PostgreSQL verification. No new provider or model dependency is required. Workflow extraction/matching correction formats inform the future producer handoff; this change does not connect the services.

Excluded: initial case creation (038), analysis submission/import (038/039), business resolutions/rejection/reopening (040/041), automatic clearance (050), review UI (058), reference-master edits, adding/deleting invoice lines and file uploads. Synthetic persisted cases provide acceptance until 038 exists. No mock rerun/clearance is claimed.
