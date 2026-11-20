# Proposal

## Why

xSyncrAI-038 commits immutable owner analysis requests but leaves them pending; closing the browser must not interrupt dispatch or result recovery. Story 039 needs reliable transport and guarded import while 050 remains responsible for connecting the real business pipeline and authorizing derived outcomes.

## What Changes

- Add an application sync process with durable claims, stable submission retries, polling, bounded failures and restart recovery.
- Hydrate snapshot-pinned immutable source rows/correction authority and hash-verified original evidence through private read-only access; freeze the complete bundle before submission.
- Define a closed versioned business transport and an explicit mapping from application snapshots, with complete shared context and independently pinned consumer contracts; reject diagnostic/skeleton substitution.
- Add atomic, idempotent result persistence and current-state fencing, preserving late results as historical without overwriting corrections or decisions.
- Expose real owner execution status through scoped application APIs and the batch workspace.
- Activate the sync process in configured Compose with private service credentials and explicit migrations.
- Keep 046–049 runner orchestration and auto-clear policy in 050. Until that capability is available, expose unsupported capability safely; contract fixtures are verification evidence only.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `analysis-persistence`: explicit business transport mapping, application delivery leases, bounded recovery, guarded import and truthful execution status without business outcome authority.
- `local-development-environment`: configured application sync process, private capabilities, readiness and safe lifecycle.

## Impact

Story: [xSyncrAI-039](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-039--implement-sync-dispatch-and-result-import). Dependencies: 038 and 045 In Review with recorded technical evidence; 044 Done. No dependent story is declared complete.

Targets include application migrations, backend sync/client/import modules, workflow transport validation, released HTTP contracts and independent consumer copies, frontend batch execution feedback, Compose lifecycle and disposable integration verification. Authority remains the [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [038 interface](../../../../backend/ANALYSIS.md), and [045 plan](../../implement-durable-workflow-jobs/design.md). Existing immutable requests, diagnostic behavior and skeleton transport remain compatible. No client intake, PDF import, reviewer-decision UI, payment, commit, deployment or archive is included.
