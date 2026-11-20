# Proposal

## Why

Owners need to stop pending external access and inspect traceable client submissions before explicitly initiating reconciliation. Story xSyncrAI-033 supplies accepted-submission authority for future client-origin analysis. The November 19 owner-only 038 revision rejects client-origin evidence and can proceed without this story after its own prerequisite reviews.

## What Changes

- Add owner-only pending-request revocation with atomic session invalidation and serialization against client upload admission/finalization.
- Expose a persistent, bounded owner inbox and submission inspection with client labels, file validation/normalization states and audit history.
- Define an authoritative accepted-submission eligibility check for explicit owner start; submission never starts analysis automatically. Story 038 owns analysis request creation and 039 dispatch/import.
- Preserve completed submission receipts and existing evidence validation/finalization contracts; revocation is not evidence deletion.
- Gate implementation on delivered 028/032 interfaces; do not implement those stories implicitly.

## Capabilities

### New Capabilities
- `client-intake-oversight`: Owner revocation, submission inspection and validated-intake eligibility for the explicit analysis boundary.

### Modified Capabilities
None. Existing tenant authority and owner intake requirements are reused unchanged.

## Impact

Application API, application-owned PostgreSQL migrations/privileges where needed, contract snapshots, backend/database verification, and accounts/intake integration documentation. No workflow-service access to invitation/session records.

Story: [xSyncrAI-033](../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-033--implement-revocation-and-owner-intake-inbox). Dependencies: 028 and 032, both To Do at planning time. Sources: [accounts/intake](../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md#secure-client-intake), [architecture](../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [mock walkthrough](../../../mocks/README.md#client-upload-simulation) and `clientRequestsPage` in [mock](../../../mocks/index.html). Its request status, Revoke and client submission inbox guide API data; browser delivery belongs to 055. No client email, code or live external message is sent by this proposal.
