# Proposal

## Why

[xSyncrAI-041](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-041--implement-reruns-and-case-history-apis) needs discoverable, reproducible case history after evidence changes and reruns. Existing correction, submission, sync and decision services retain the records, but readers cannot discover every revision/run or inspect an earlier run's findings independently of the current accepted result.

## What Changes

- Add bounded case revision and run discovery with links to existing immutable revision detail, correction records and decision receipts.
- Add run-bound inspection of pinned input/context/version metadata, execution/import disposition, checks, explanations, citations and resolution applicability. Distinguish historical analysis from current accepted outcomes and incomplete processing.
- Reuse owner correction/link commands and explicit case reruns from 037/038/039; verify changed evidence requires renewed review under 040's semantic resolution basis. Preserve unchanged rerun, retry, rejection and late-result guards.
- Treat newly associated evidence as eligible evidence already included in the finalized batch. Preserve closed finalized membership; later uploads, cross-batch linking and batch amendments need separate design. A correction and an explicit rerun remain separate commands.
- Deliver API contracts and synthetic persisted acceptance evidence for later 058 history viewers. Preserve existing current-case and revision-detail contracts.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `case-inspection`: Discover revisions and logical runs; inspect run-pinned historical inputs, findings and decision applicability through authorized bounded reads.

## Impact

Application API models/routes and read services around `case_inspection`, `case_corrections`, `analysis_requests`, `business_inspection` and decision inspection; additive HTTP contracts and consumer snapshots; a forward application migration for durable resolution applicability observations and scoped read support if required by the design. Published migrations and retained requests/results stay immutable.

Dependencies: 037/038/039 are delivered; 040 is implemented and In Review, with contract review and retained-target deployment pending. Apply must verify these concrete interfaces without advancing their statuses. [Architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [corrections](../../../../backend/CORRECTIONS.md), [analysis](../../../../backend/ANALYSIS.md), [decisions](../../../../backend/DECISIONS.md) and [case reads](../../../../backend/CASES.md) own existing behavior.

Experience reference: [Harbor Packaging correction/rerun and Case history](../../../../mocks/README.md#review-workflow-update-walkthrough), with separate input revision and analysis run identities in the [mock](../../../../mocks/index.html). Browser viewers and Save & rerun remain 058; this change supplies their APIs. No new business rules, model calls, client intake, uploads, payment authority or automatic reruns.
