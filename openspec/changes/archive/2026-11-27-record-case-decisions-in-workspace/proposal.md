# Proposal

## Why

Owners can inspect, correct and request reruns in xSyncrAI, but cannot yet record scoped business decisions in the browser. The implemented 040 APIs now provide the authority, eligibility and immutable receipts needed for the next bounded slice of [xSyncrAI-058](../../../../tasks/xSyncrAI-058.md).

## What Changes

- Add owner-only resolve, reject and local request-information flows with explicit scope, rationale, authority basis and review before submission.
- Show server eligibility and whole-analysis blockers, preserve exact retries after uncertain writes, and distinguish committed receipts from refreshed current outcomes.
- Add bounded decision receipt inspection for authorized readers, including safe legacy receipt-unavailable handling.
- Connect Save & next to refreshed server queue discovery while preserving filters and skipping waiting/nonactionable cases.
- Reuse existing checks, evidence, corrections, reruns and history. Full 041 revision/run viewers and evidence-link editing remain later 058 slices; this proposal does not complete the story.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `exception-queue-workspace`: extend the initial read-only destination with explicit owner decisions, receipt inspection and post-save navigation, preserving existing inspection and navigation behavior.

## Impact

Frontend case components, typed API adapters and tests; existing application decision and queue APIs only. No new backend operation, migration, provider dependency or payment authority. Compatible API with explicit app_0028 deployment is required for real-service acceptance; 040 remains In Review. The [decision contract](../../../../backend/DECISIONS.md), [storage specification](../../../specs/evidence-case-storage/spec.md) and [mock walkthrough](../../../../mocks/README.md#review-workflow-update-walkthrough) constrain behavior. The mock's automatic post-correction clearance remains simulated; corrections and reruns retain separate confirmations.
