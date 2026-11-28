# Proposal

## Why

[xSyncrAI-063](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-063--test-workflow-recovery-and-stale-result-safety) needs repeatable release evidence that durable requests survive interruption and late results cannot overwrite current business state. Existing component probes cover many safeguards, but skeleton recovery and historical implementation reports do not establish recovery across the current connected business pipeline.

## What Changes

- Add an isolated recovery acceptance command over real application/workflow APIs, sync and workflow workers, PostgreSQL and deterministic synthetic CSV/EML reconciliation.
- Exercise lost responses, process termination/restart, expired and replaced leases, stored-result recovery, repeated imports and corrections during execution using observable fault boundaries.
- Verify durable identities, immutable payload fingerprints, atomic accepted effects, historical dispositions, failed-rerun retention and scoped execution/history reads.
- Compose existing focused probes with offline recorded-provider regressions for matching/PDF recovery, including cached extraction and indeterminate-call non-redispatch. This does not establish live-provider reliability.
- Produce a bounded machine-readable report and operational instructions with owned-resource cleanup and explicit scenario results.

## Capabilities

### New Capabilities

None. This is verification tooling for existing contracts.

### Modified Capabilities

None. Existing [analysis persistence](../../../specs/analysis-persistence/spec.md), [case corrections](../../../specs/case-corrections/spec.md) and [case inspection](../../../specs/case-inspection/spec.md) already own the behavioral requirements. `skip_specs: true` deliberately avoids duplicating or changing them for test tooling. Any discovered contract change requires separate planning.

## Impact

Primary additions are a recovery harness, focused test support, reports and documentation; reuse `database/verify_sync.py`, `database/verify_business_pipeline.py`, `database/verify_workflow.py`, `database/verify_history.py` and the owned Compose patterns in `scripts/verify_business_workspace.py`. Service changes, if required, are limited to evidence-backed fixes preserving existing contracts and narrowly scoped test seams; no production fault endpoints, new migrations or HTTP release are planned.

Dependencies are 039/045/050 (Done) and 041 (implemented, In Review). Review status remains unchanged. The baseline uses no provider calls or evaluation labels; retained environments, held-out evaluation (064), final demo acceptance (069), client intake and payment authority are outside scope. See [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [sync contract](../../../../backend/SYNC.md) and [task record](../../../../tasks/xSyncrAI-063.md).
