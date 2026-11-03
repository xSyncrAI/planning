# Proposal

## Why

xSyncrAI-016 must define the synthetic scenario and label contract before the generator (017), adapters (024), pipeline design (043), split enforcement (019), and deterministic rules (048) can proceed without guessing. The [business-scenario draft](../../../../docs/product/xSyncrAI-MVP1-Business-Scenarios.md) supplies example outcomes, but its record fields are illustrative and its receipt, rounding, duplicate, layout, and split conventions were unconfirmed. Exploration with the story owner settled those fixture-level policies; this change records them as a reviewable contract and identifies the interface decisions still owned by xSyncrAI-005/008 and related stories.

## What Changes

- Define fixture contract v0.1 for the procure-to-pay Business Pack: record schemas, lexical/value classification, identities and linked IDs, supported layouts (invoice CSV, supplier/PO/receipt CSV, two text-based invoice PDF layouts, one EML format), and provenance conventions.
- Define expected-outcome semantics for fixtures: check dependencies and results, multi-line invoices, zero tolerance with per-line rounding, shared-receipt coverage and cumulative PO-quantity checks, unconfirmed and unsupported demand, duplicate candidates, scoped human decisions, and processing/freshness/outcome separation.
- Define exception combinations, the development contract suite, the held-out acceptance cohort, family-based split boundaries, metric keys, reporting denominators, and label/runtime isolation.
- Deliver a versioned fixture-contract document and an exact case manifest during apply, reconcile the draft scenario document with them, and record alignment outcomes with the owners of 005/006/008/019/022/024/027/040.
- No generator, adapter, application feature, migration, or test harness is implemented. Several conventions are fixture assumptions for v0.1 and are not product-wide policy.

## Capabilities

### New Capabilities

- `synthetic-fixture-inputs`: Record schemas, value classification, identities, supported source layouts, and provenance conventions for synthetic procure-to-pay fixtures.
- `synthetic-fixture-expectations`: Expected check results, receipt/PO coverage, duplicate handling, decision effects, and case outcome semantics that fixture labels assert.
- `synthetic-dataset-evaluation`: Fixture inventory, family-based split boundaries, metric keys, reporting denominators, and isolation of labels from runtime and tuning.

### Modified Capabilities

None. Existing application, workflow, and navigation specifications are unchanged.

## Impact

Apply work adds a contract document and manifest under `docs/`, updates the scenario draft to link the contract, and maintains `tasks/xSyncrAI-016.md`. Story 016 formally depends on xSyncrAI-005 and xSyncrAI-008, both To Do when this proposal was written (005 is now Done; storage alignment is recorded in design D13). This proposal proceeds at the logical-contract level and keeps numeric precision, ID formats, snapshot/issue persistence, label storage, API enums, provenance storage, and intake idempotency as explicit alignment dependencies. TXT email support remains open with story 024. Story 016 cannot be marked Done until those contract-level alignments are recorded. Held-out values, inputs, and answer labels are not authored in this repository change; only scenario types, structure, and aggregate counts are documented.
