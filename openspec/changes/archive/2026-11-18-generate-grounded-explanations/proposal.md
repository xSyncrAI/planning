# Proposal

## Why

[xSyncrAI-049](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-049--generate-grounded-explanations-with-a-fallback) needs readable explanations of the verified extraction, matching and reconciliation delivered by 046–048. The current business skeleton only echoes check IDs/results; it cannot explain the real checks, uncertainty or shared findings.

## What Changes

- Add a standalone explanation workflow over verified frozen reconciliation evidence, retaining unchanged checks and false production eligibility.
- Build complete deterministic structured claims and readable sentences first, with resolvable check/evidence citations and explicit uncertainty.
- Add optional explicit OpenAI selection/ordering of supported claims; reject unsupported claims, references, altered facts or omitted required findings, and retain the deterministic explanation on model failure.
- Preserve shared findings once, with their participants and exact values; prioritize failures, uncertainty and relevant passing checks without inventing causes or combined exposure.
- Verify offline grounding, fallback, budgets, tampering, resource bounds and compatibility; provide synthetic walkthroughs and an explicit bounded live development-evaluation path.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `bounded-business-analysis`: Add verified explanation inputs, structured grounded claims, deterministic rendering, optional provider presentation, fallback and standalone verification requirements.

## Impact

Planned additions are in `agentic-workflow/` contracts, workflows, provider/configuration adapters, one-shot command, tests and examples. Reuse reconciliation replay and the shared budget, rather than expanding the skeleton contract. Follow the [bounded workflow design](../../../../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md) and [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md). The [Case detail mock](../../../../mocks/README.md) supplies the eventual explanation/source-navigation experience; no browser implementation is included here.

No released HTTP contract, database, application submission/import, durable job, reviewer disposition, clearance policy or payment behavior changes. Dependencies 046/048 are Done; 047 remains In Review. Planning does not resolve that review or claim integrated MVP acceptance.
