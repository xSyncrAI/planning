# Proposal

## Why

[xSyncrAI-047](../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-047--implement-exact-first-matching-and-ambiguity-handling) needs evidence-backed identity links before reconciliation can safely compare invoices with orders and receipts. The 044 matching stage is still an unconfirmed stub; 046 now supplies validated fields and citations, but unresolved identities must not become falsely complete receipt coverage.

## What Changes

- Deliver a separately runnable, credential-free matching slice consuming verified 046 extraction output and frozen supplier, PO and receipt context.
- Resolve exact supplier, PO and PO-line identities, validate receipt associations, and preserve repeated/conflicting reference evidence.
- Emit confirmed links, unresolved candidates, completeness and uncertainty scope, evidence lineage and review blockers using fixture-v0.1 rules.
- Consume supplied reviewer confirmations with revision and authority lineage; do not create or persist reviewer actions.
- Provide a bounded optional suggestion interface with scripted offline tests. Suggestions cannot confirm links, override exact results or narrow authoritative candidates. No live AI adapter or paid evaluation is included.
- Preserve existing diagnostic, business-skeleton and extraction commands; keep production eligibility false.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `bounded-business-analysis`: executable exact-first matching, reference conflict handling, conservative candidate completeness, suggestion isolation and standalone matching verification.

## Impact

Planned additions are local matching contracts, workflow modules, a one-shot command, examples and tests under `agentic-workflow/`, plus its README and the maintained bounded workflow design. Reuse extraction evidence/value validation and budget infrastructure without importing backend Python modules. No HTTP release, database migration, application import, durable job, clearance policy or UI change is planned.

Owning references: [fixture contract §§7, 10, 12.5–12.6 and 14.6](../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md), [bounded workflow design](../../../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md), [046 delivery](../../../tasks/xSyncrAI-046.md), and [task record](../../../tasks/xSyncrAI-047.md). Dependencies 017/043/046 are Done; 024 remains In Review despite delivered normalization. This plan does not resolve that review. Reconciliation calculations remain 048; explanations 049; persistence and application integration remain their owning stories.
