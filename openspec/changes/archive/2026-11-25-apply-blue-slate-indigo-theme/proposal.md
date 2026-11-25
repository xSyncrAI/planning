# Proposal

## Why

xSyncrAI-073 brings the delivered application into line with the approved final light blue-slate and indigo mock. The current shared theme and local overrides still use ivory and terracotta, while maintained shell/account specs explicitly describe that superseded palette.

## What Changes

- Apply shared React/Material UI tokens for the blue-slate canvas, white content surfaces, cool headers and subtle shadows, indigo actions/links/focus, and navy navigation.
- Replace superseded local styling across delivered account, overview, intake, queue, case, placeholder and dialog surfaces; retain readable explanation panels, white evidence paper and distinct semantic states.
- Provide reusable processing-dialog surface tokens for 074 without adding processing telemetry or carousel behavior.
- Verify desktop/narrow presentation, control states, contrast and existing frontend regressions, retaining screenshots.
- Update the shell/account presentation requirements to resolve the acknowledged palette conflict. Queue behavior (075), check ordering/cards (076), processing behavior (074), and additional review/evaluation features remain in their own stories.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `workspace-navigation`: replace the superseded shell palette and define shared presentation and accessible component-state behavior across delivered workspace surfaces.
- `owner-account-onboarding`: align account presentation with the shared cool palette and indigo actions while retaining all existing account interactions.

## Impact

Story: [xSyncrAI-073](../../../../tasks/xSyncrAI-073.md), with completed dependencies 051 and 052. Acceptance is owned by the [backlog](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.json); appearance is owned by the final overrides in [mock](../../../../mocks/index.html) and [walkthrough](../../../../mocks/README.md). Product scope remains [MVP 1](../../../../docs/product/SyncrAI-MVP1-Features.md).

Affected implementation: `frontend/src/theme/theme.ts`, shared layouts, local surface/focus overrides and existing component/dialog consumers. Verification uses the existing frontend checks and browser flows. No API, database, provider, dependency or business-authority changes are required. Planning leaves 073 To Do and does not modify historical archived changes.
