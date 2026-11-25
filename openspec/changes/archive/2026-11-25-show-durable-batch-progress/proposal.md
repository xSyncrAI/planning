# Proposal

## Why

xSyncrAI-074 needs honest, durable batch progress while users browse. Existing execution totals survive reload, but broad worker states cannot drive the mock's five-stage carousel or distinguish recent progress from unavailable observation.

## What Changes

- Report real validation/readiness, extraction, matching, reconciliation and outcome-preparation activity through versioned, authorized application progress inspection.
- Persist ordered, lease-fenced stage observations and distinguish unique files from per-request execution work, including concurrent stages, retries and partial failures.
- Add a nonblocking processing dialog and reopenable workspace banner, recovering durable identities after reload and preserving navigation.
- Retain all five stage icons with approximately 1.4-second transitions, centered active-stage explanations, reduced-motion support and accessible status updates. Confirmed completed stages are presented in order with their actual completed state, independently of execution timing.
- Preserve existing submission, result import, authorization and business-outcome authority; progress grants no clearance or payment authority.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `analysis-persistence`: Durable, versioned stage observations and scoped progress aggregation with recovery and freshness semantics.
- `owner-intake-workspace`: Five-stage progress dialog, workspace banner, background navigation and accessible server-driven transitions.

## Impact

Story: [xSyncrAI-074](../../../../tasks/xSyncrAI-074.md), with all six backlog dependencies recorded Done. Acceptance remains owned by the [backlog](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.json).

Affected areas: workflow business/PDF pipelines, child/supervisor transport, durable storage and migrations; application sync projection, analysis inspection and HTTP contracts; frontend batch actions and authenticated workspace layout. No new external service is required. Existing immutable request/result envelopes remain compatible.

References: [mock processing dialog and banner](../../../../mocks/README.md), [interactive mock](../../../../mocks/index.html), [application analysis](../../../../backend/ANALYSIS.md), and [integrated pipeline](../../../../agentic-workflow/PIPELINE.md). Mock autoplay, navigation controls, fixed outcomes and timers remain design-only. No paid calls, implementation or delivery-date commitment are included in this proposal.
