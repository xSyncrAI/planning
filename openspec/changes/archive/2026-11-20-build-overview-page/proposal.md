# Proposal

## Why

xSyncrAI-053 still presents an Overview placeholder even though story 042 now delivers authoritative operational summaries. Owners need a clear view of real processing, current outcomes and invoice value under review, with reliable routes into the work requiring attention.

## What Changes

- Replace `/overview` with the mock-aligned organization-wide summary, explicit denominators, observation time, current outcomes and processing/freshness context.
- Show exact invoice values separately per currency with coverage; never infer discrepancy, loss, accuracy or payment authority.
- Show all seven API attention categories and two labeled queue links per category and review-required total: Awaiting review and Awaiting information. Preserve existing single-status queue contracts.
- Adapt the mock sidebar to one bounded, server-ordered review candidate with real case identity and a case-inspection link; do not invent evidence explanations or priority ranking. Show honest empty/unavailable states and API-backed processing context.
- Route New batch into the existing owner intake flow; retain public development diagnostics at `/diagnostics` while removing the diagnostic panel from the business Overview.
- Preserve session/organization isolation, explicit refresh/retry, accessible loading/errors and responsive layouts.

## Capabilities

### New Capabilities

- `reconciliation-overview`: Browser presentation of scoped operational summaries, exact money coverage, queue drill-downs and a real review candidate.

### Modified Capabilities

- `workspace-navigation`: Recognize delivered Overview content and separate business summaries from public development diagnostics.

## Impact

Story: [xSyncrAI-053](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-053--build-the-overview-page); dependencies 042 and 051 are Done. References: [summary handoff](../../../../backend/SUMMARY.md), [Overview mock](../../../../mocks/index.html) and [walkthrough](../../../../mocks/README.md).

Frontend routing, a summary consumer, Overview components/tests, browser acceptance and frontend documentation will change. Existing summary/case/intake APIs and HTTP candidate 9.2.1 are reused; no database, workflow, API schema or queue contract changes are planned. Evaluation UI, batch selection, reviewer decisions, corrections and the broader 069 connected acceptance harness remain outside this story. Planning leaves story status To Do.
