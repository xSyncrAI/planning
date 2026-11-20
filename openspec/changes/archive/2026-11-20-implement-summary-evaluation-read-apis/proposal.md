# Proposal

## Why

The connected owner pipeline now persists accepted outcomes, but Overview consumers cannot retrieve authoritative aggregate counts. Story [xSyncrAI-042](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-042--implement-summary-and-evaluation-read-apis) needs operational summaries that preserve case-state semantics and distinguish workflow activity from independently measured quality.

## What Changes

- Add authorized organization and batch summary reads with case, batch, processing, freshness and outcome counts, queue-compatible attention counts and exact invoice amounts under review by currency.
- Expose counting units, denominators and scope explicitly. Historical clearances, retries and shared findings must not inflate current case counts.
- Add a separate evaluation read representation with explicit unavailable values, reasons and nullable dataset/run metadata. The user confirmed on November 20, 2026 that this slice does not implement measured-result publication or run held-out evaluation.
- Supply additive HTTP contracts and disposable PostgreSQL verification for read authority, consistent snapshots, state transitions and label isolation.
- Preserve story acceptance and To Do status. Evaluation computation/publication remains future work; unavailable responses are not evidence of measured quality or full evaluation delivery.

## Capabilities

### New Capabilities

- `reconciliation-summary`: Authorized operational aggregates and a separate explicit evaluation-availability contract for organization/batch consumers.

### Modified Capabilities

None. Existing case-inspection, business-api-contracts and synthetic-dataset-evaluation semantics are reused without changing their requirements.

## Impact

Application API routes/services/models, versioned HTTP exports and pinned consumers, backend tests and a disposable database verifier. No workflow graph, runtime label grants, schema migration or frontend page is planned. Story 053 consumes these APIs; 059/064 retain evaluation UI/execution work, and a future explicitly scoped change must implement publication before measured results can be served.

References: [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [case inspection](../../../specs/case-inspection/spec.md), [evaluation isolation and denominators](../../../specs/synthetic-dataset-evaluation/spec.md), [Overview/Evaluation mock](../../../../mocks/index.html) and [mock walkthrough](../../../../mocks/README.md). Prerequisites are 019 (Done), 036 (In Review with recorded technical readiness) and 039 (Done); delivered 050 supplies the accepted outcomes used by the connected demo.
