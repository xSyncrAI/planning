# Proposal

## Why

xSyncrAI-040 needs a persistent owner decision API so reviewed exceptions can be resolved, invoices rejected, and information requests recorded without bypassing evidence blockers. Storage and inspection already retain decision lineage, but there is no live decision command connecting those foundations to application-owned outcomes.

## What Changes

- Add organization/case-scoped owner-only `resolve`, `reject`, and `request_more` commands with required rationale, authority basis, expected version and durable idempotent receipts.
- Resolve only explicitly selected current business issue observations; preserve other blockers and require current complete analysis before human closure.
- Atomically publish the decision, evidence/scope references, case outcome/version and history. Retain authoritative rejection and protect decisions from late workflow results.
- Expose bounded decision eligibility, issue identities and receipts for later workspace integration; retain original check observations and prior decisions.
- Keep request-more local to case tracking: no outbound email, payment authority, grouping, browser decision controls or general rerun/history expansion. Those remain separate stories.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `evidence-case-storage`: Extend the existing atomic decision and stable scoped-resolution boundary with the owner command, eligibility, receipt, closure and applicability requirements.

## Impact

- Story: [xSyncrAI-040](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-040--implement-scoped-reviewer-decisions), dependent on delivered 036/037; task [040](../../../../tasks/xSyncrAI-040.md). Planning leaves status To Do, owner Unassigned.
- Application API models/router/service, restricted database functions/migrations, case inspection/summary projections, import guards, HTTP contract exports/examples and focused database/API acceptance tests.
- Follow [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [product decision semantics](../../../../docs/product/SyncrAI_Product_Context_and_Roadmap.md#case-outcomes-and-decisions), and the [mock walkthrough](../../../../mocks/README.md): Review workspace decision dialog, partial issue resolution, missing-input refusal, duplicate rejection and Case history. Mock browser-only mechanics are not persistence evidence.
- No workflow business-rule changes or new infrastructure. Preserve active 058 correction/history/rerun changes; 041 owns general reevaluation/history APIs and 058 owns decision UI delivery.
