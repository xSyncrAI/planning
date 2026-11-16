# Proposal

## Why

xSyncrAI-043 must give downstream graph, extraction, matching, rules, and explanation stories a consistent bounded execution contract. The existing workflow only normalizes a diagnostic message; the architecture outlines business stages but does not define their state interfaces or execution budgets.

## What Changes

- Define the business graph's immutable input, node outputs, review branches, output validation, and source/derived provenance contracts.
- Specify deterministic versus AI responsibilities and a restricted provider adapter with the user-approved timeout, attempt, and total-call budgets.
- Define failure/fallback behavior and the boundary between graph execution and future durable job retries.
- Deliver a documentation/design spike, with a concrete handoff to 044–050; no business graph, provider integration, queue, API, or UI implementation in 043.

## Capabilities

### New Capabilities

- `bounded-business-analysis`: Design contract for bounded evidence analysis, node responsibilities, review routing, provider budgets, and provenance. Runtime conformance is delivered by downstream stories; 043 delivers the reviewed design and handoff.

### Modified Capabilities

None. Existing analysis-persistence, business-api-contracts, and diagnostic requirements remain applicable without modification.

## Impact

Planning and later maintained architecture documentation only for 043. Downstream implementations target `agentic-workflow/src/`, application dispatch/import, and shared business contract tooling; published contract releases remain immutable. No new dependency or model credentials are required for this spike.

Sources: [story acceptance](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-043--design-the-bounded-langgraph-pipeline), [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md#5-langgraph-workflow), [fixture contract](../../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md), and [task record](../../../../tasks/xSyncrAI-043.md). Prerequisites 003, 008, and 016 are Done. The proposal does not complete any downstream story.
