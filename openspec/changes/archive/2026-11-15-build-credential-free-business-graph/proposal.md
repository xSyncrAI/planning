# Proposal

## Why

[xSyncrAI-044](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-044--build-a-simple-end-to-end-graph) needs an executable business-analysis skeleton after 043's design. The existing message-normalization diagnostic cannot verify business input, provenance, provider budgets or advisory results.

## What Changes

- Add a separate compiled LangGraph following the [bounded workflow design](../../../../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md), with closed request/result models and stage-owned state.
- Run one validated synthetic sample through in-memory evidence resolution, deterministic extraction, validation, matching/check stubs, advisory analysis and grounded explanation/fallback. Compute sample line arithmetic from input using Decimal; identify other stub observations explicitly.
- Add restricted credential-free provider stubs, execution budgets and failure-injection tests using an injected clock.
- Provide a separate one-shot JSON command and sample, preserving the current diagnostic HTTP and CLI contracts.
- Document the limited demonstration and downstream ownership. No durable jobs, real providers, production rule catalogue, application import, reviewer decisions or payment actions.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `bounded-business-analysis`: add executable skeleton, sample and standalone invocation requirements under the existing bounded-analysis capability. Existing design and downstream requirements remain intact.

## Impact

Implementation will affect workflow-service contracts, graph/stage modules, provider/budget abstractions, a new one-shot command, examples, tests and README. Existing LangGraph/Pydantic dependencies suffice. Local executable models will be checked against the pinned business foundation without importing backend Python or modifying immutable contract releases. No HTTP routes, OpenAPI release, database schema, frontend or application API changes are planned. Prerequisites 003/008/043 are Done; 045–050 retain their scope.
