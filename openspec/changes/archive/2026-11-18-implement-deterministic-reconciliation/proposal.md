# Proposal

## Why

Story [xSyncrAI-048](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-048--implement-deterministic-reconciliation-rules) needs executable reconciliation after verified extraction and exact-first matching. The current business skeleton has sample arithmetic and declared rule stubs; it cannot establish batch receipt coverage, price exceptions or duplicate candidates.

## What Changes

- Add a separate bounded, credential-free reconciliation invocation over verified extraction/matching evidence and an immutable batch invoice registry.
- Implement the [fixture-v0.1 catalogue](../../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md): field/evidence prerequisites, decimal arithmetic, price and unit compatibility, cumulative receipt coverage, PO ceilings and exact duplicate detection.
- Preserve confirmed, potential and unbounded demand, shared check participation, supported/unsupported classifications, compared values and source/derived lineage with immutable pack/rule versions.
- Verify development fixtures and adversarial boundaries with labels outside runtime input; preserve existing diagnostic, skeleton, extraction and matching commands.
- Keep production eligibility false. Durable jobs, application import, reviewer disposition persistence, explanations and integrated clearance remain their owning stories.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `bounded-business-analysis`: add executable deterministic batch reconciliation and its standalone verification boundary alongside existing extraction and matching stages.

## Impact

Add workflow-owned reconciliation contracts, pure procure-to-pay rules, graph/runner, examples and offline tests under `agentic-workflow/`; update its README and bounded design documentation during implementation. Reuse the evidence replay and matching semantics delivered by 046/047, including the active [047 change](../../implement-exact-first-matching/design.md). No database migration, released HTTP contract, frontend, provider dependency or paid model call is planned. Dependencies 016/017/020 are Done; 047 remains In Review and its acceptance is not implied by this proposal. Fixture tolerances are local policy, not product-wide defaults.
