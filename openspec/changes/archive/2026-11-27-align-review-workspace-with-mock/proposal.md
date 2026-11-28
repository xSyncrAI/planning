# Proposal

## Why

[xSyncrAI-077](../../../../tasks/xSyncrAI-077.md) closes substantial differences between the delivered review queue/case workspace and the final interactive mock. Earlier functional and theme verification did not establish visual parity; the existing functional review controls must survive the correction.

## What Changes

- Align shared shell dimensions, typography, queue heading/cards/filters, supplier-invoice identity, result column, compact rows, supporting sidebar and batch strip against the final effective mock.
- Add bounded authorized result/context projections where current collection data cannot support the reference truthfully; retain exact values, current versus historical distinctions, server search/count/pagination and safe unavailability.
- Recompose existing case comparisons, sources, explanation/checks, corrections, relationships, reruns, decisions and histories into the reference hierarchy without duplicating mutation ownership.
- Account for all G01–G14 gaps and every review mock interaction through evidence or explicitly approved disposition. Require matched desktop/390px captures, independent visual review and retained-environment version identity before Done.
- Coordinate with 058's now archived functional-completion work and In Review status; this change neither accepts 058 nor changes its functional contracts.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `exception-queue-workspace`: Reference-aligned queue/case composition, grounded supporting context and complete visual/interaction acceptance.
- `case-inspection`: Additive bounded reconciliation-result and queue-context read projections with explicit scope, freshness and availability.
- `workspace-navigation`: Reference geometry and typography across the shared shell, preserving current authority and responsive navigation.

## Impact

Frontend shell/theme and `frontend/src/cases/` composition; application case projections/models/routes and published HTTP contracts; targeted API, component and actual-service browser verification. Reuse React/Material UI/DataGrid and existing processing, intake and decision APIs. No new provider calls, policy execution, clearance authority, messaging, workflow orchestration or database migration is presumed. Any required index/migration must be justified by projection performance evidence during implementation.

Owning references: [backlog acceptance](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-077--align-the-review-queue-and-case-workspace-with-the-mock), [mock](../../../../mocks/index.html), [walkthrough](../../../../mocks/README.md), [058 functional review](../../../../tasks/evidence/xSyncrAI-058/functional-independent-review.md). The design records source audit and remaining capture limitations explicitly.
