# Proposal

## Why

xSyncrAI-045 needs recoverable workflow execution beyond the existing one-shot commands. PostgreSQL already stores immutable jobs and fenced leases, but no consumer, retry scheduler or durable HTTP boundary uses that foundation.

## What Changes

- Add authenticated, versioned internal submission and status endpoints with durable acceptance, immutable payload replay and visible terminal failures.
- Add a separate queue consumer around the credential-free 044 business graph: short committed claims, independent heartbeat, fenced publication, bounded transient retries and crash recovery.
- Extend the workflow schema through a new migration for safe retry transitions, attempt metadata and enforcement of the three-execution cap; preserve the published baseline.
- Activate one real workflow worker in configured Compose environments and verify recovery against disposable PostgreSQL.
- Preserve demonstration/stub limitations, database-free diagnostics and existing standalone commands. Orchestration of 046–049, application dispatch/import (038/039), production clearance, manual-retry UI and node checkpoints are outside this change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `analysis-persistence`: specify durable workflow submission, status, short claims, independent renewal, retry scheduling, attempt evidence and bounded recovery under existing fencing and immutability contracts.
- `local-development-environment`: activate the workflow consumer with private runtime credentials, truthful readiness and safe lifecycle while application sync processing remains deferred.

## Impact

Story: [xSyncrAI-045](../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-045--implement-durable-workflow-jobs-and-leases). Dependencies 006 and 044 are Done. Design authority: [architecture](../../../docs/architecture/SyncrAI-MVP1-Architecture.md) and [bounded workflow design](../../../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md).

Implementation will affect workflow API/contracts, queue storage and worker modules, workflow migrations/catalog verification, Compose/private configuration and isolated acceptance tooling. Publish compatible HTTP snapshots through existing contract tooling; consumers remain independently pinned. No browser or application case mutation is introduced. PostgreSQL remains the queue backend; no Redis or persistent LangGraph checkpointer is added.
