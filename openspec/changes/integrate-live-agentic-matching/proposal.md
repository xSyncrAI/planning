# Proposal

## Why

The connected owner workflow currently runs without a live model, while its matching hook cannot expose a reviewable investigation. xSyncrAI-071 adds demonstrable live OpenAI evidence investigation before the stakeholder demo, preserving deterministic business authority.

## What Changes

- Add explicit server-controlled live matching after exact matching, with model-chosen candidate-list and evidence-inspection tools over frozen authorized CSV/EML snapshots.
- Return independently validated cited hypotheses or explicit abstention; preserve confirmed links, complete candidate sets, deterministic checks and application-owned outcomes.
- Introduce versioned investigation records and integrated transport, durable call/spend reservations, replay without provider calls, guarded persistence/import and existing case inspection display.
- Retain deterministic default mode and truthful unavailable, failure, abstention and fallback states. Keep 180-second execution and legacy six-attempt limits; explicitly frozen v3 limits now support the user-authorized bounded rerun (up to eight calls/case and 24/batch/execution).
- Require offline adversarial/recovery checks and separately authorized bounded browser-to-provider-to-persisted-result acceptance, with ambiguity, abstention, exact-match control and outage evidence for 069.
- Exclude PDF/field extraction integration (072), Anthropic (070), general email investigation, reviewer decisions and payment actions.

## Capabilities

### New Capabilities

None; extend the existing analysis and inspection boundaries.

### Modified Capabilities

- `bounded-business-analysis`: bounded live matching tools, closed recommendation validation, explicit multi-turn budget semantics and live acceptance evidence.
- `analysis-persistence`: durable reservations and recorded investigation replay, versioned transport and guarded recommendation import.
- `case-inspection`: authorized read-only display of recommendations, uncertainty, citations and actual participation/failure state.

## Impact

Workflow matching/contracts, shared budget, integrated graph, durable child/supervisor and configuration; application dispatch/contracts, independent validation, migrations/import and case reads; React case inspection; Compose and runbooks; disposable pipeline/browser acceptance and 069 handoff. Reuse 047/045/039/050/057 interfaces while preserving historical contracts and their current review statuses. No new provider dependency is expected beyond the existing OpenAI SDK. Model selection and paid-test authorization remain pending and do not block offline implementation.

Story: [xSyncrAI-071](../../../tasks/xSyncrAI-071.md). Sources: [pipeline](../../../agentic-workflow/PIPELINE.md), [sync](../../../backend/SYNC.md), [mock walkthrough](../../../mocks/README.md).
