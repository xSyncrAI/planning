# Owner intake inspection response migration

Release 3.0.0 completes the new owner intake endpoints introduced in candidate 2.4.0. The GET batch inspection response previously had an unconstrained schema; it now declares the batch identity and intake operation, transfer attempt and ordered document fields already returned by the implementation. Contract comparison correctly treats narrowing an unconstrained response as breaking, so this uses a new major.

Consumers of GET /api/v1/organizations/{organization_id}/batches/{batch_id} should use BatchInspection and its nested OperationState, TransferState and DocumentState components. No existing account or diagnostic endpoint, foundation identity, retry equality or workflow request changes. Files remain staged; this release provides no parsing or analysis authority. Refresh consumer snapshots explicitly and run the aggregate compatibility/provenance check. The historical 2.4.0 candidate remains immutable.
