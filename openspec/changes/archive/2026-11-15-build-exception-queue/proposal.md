# Proposal

## Why

[xSyncrAI-057](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-057--build-the-exception-queue-page) needs a usable review queue over the case reads delivered by 036. The authenticated shell currently provides only a placeholder, preventing readers from finding persisted cases or returning to their search after inspection.

## What Changes

- Replace `/review` with a mock-aligned MUI Community Data Grid backed by organization-scoped API search, combined filters and bounded cursor pagination.
- Display explicit business, processing and freshness states, exact monetary values and unknown discrepancies without inventing results.
- Preserve useful queue context across case opening, return navigation, refresh and browser history; add a minimal read-only `/review/:caseId` destination with current invoice header and state. Full review actions remain in 058.
- Apply the user's November 12, 2026 agreement to adapt mock totals, metrics and suggested-review panels: show unavailable aggregates honestly rather than infer totals from one page or fetch all cases. Use Next/Previous with an unknown total.
- Provide accessible responsive loading, empty, error and permission states with session/organization isolation.

## Capabilities

### New Capabilities

- `exception-queue-workspace`: Server-backed case discovery, explicit queue states and context-preserving read-only case opening.

### Modified Capabilities

- `workspace-navigation`: Recognize the delivered Review queue and its nested case route alongside delivered intake destinations.

## Impact

Frontend routing, session return-target handling, a new case client/workspace, tests, documentation and the package lockfile will change. Add the free `@mui/x-data-grid` package compatible with the existing React/MUI stack during implementation; no paid MUI features are required. Reuse [case API contracts](../../../../backend/CASES.md), [case-inspection](../../../specs/case-inspection/spec.md) and the [mock walkthrough](../../../../mocks/README.md).

No backend contract, schema migration, case producer, analysis dispatch, decision mutation, original-evidence viewer or full case review workspace is proposed. 036 remains In Review with contract candidate 7.2.0 review pending; 051 is Done. Until 038 creates cases, real queues may be empty. Populated acceptance requires explicitly seeded synthetic cases in a disposable test environment, never runtime sample outcomes.
