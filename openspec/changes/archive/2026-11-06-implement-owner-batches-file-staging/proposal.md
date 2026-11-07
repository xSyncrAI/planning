# Proposal

## Why

[xSyncrAI-022](../../../../tasks/xSyncrAI-022.md) needs a real owner intake boundary: the current API has accounts and authorization but no batch or file routes. Downstream validation and normalization need durable, organization-owned evidence identities and recoverable private staging.

## What Changes

- Add organization-scoped batch creation and inspection and ordered, bounded owner file staging with generated private keys and visible intake states.
- Admit an entire upload request together, as confirmed by the user; retain failures and cleanup information without returning a successful partial `IntakeOccurrence`.
- Implement the existing retry identity, canonical payload equality and replay-stable document mapping, including concurrent retries and restart recovery.
- Extend guarded route registration for streaming without holding authorization transactions across body transfer; reauthorize admission and preserve fail-closed tenant access.
- Extend demo reset before enabling file writes, preserving target proof, writer quiescence, containment and interruption recovery.
- Publish live endpoint contracts and document the 023/024/054 handoff. Admission leaves files unvalidated and inaccessible to parsers.

## Capabilities

### New Capabilities

- `owner-evidence-intake`: authenticated batch lifecycle, whole-request file admission, private staging, retry identity, visible state and abandoned-attempt cleanup.

### Modified Capabilities

- `demo-environment`: reset can remove attributable demo evidence under the existing proof and quiescence boundary, with recoverable file/database sequencing.

## Impact

Application API routes, owner authorization integration, app migrations and restricted-role checks, private quarantine configuration, Compose/demo tooling, HTTP contracts and service documentation. Existing [evidence storage](../../../specs/evidence-case-storage/spec.md), [business contracts](../../../specs/business-api-contracts/spec.md) and [tenant authority](../../../specs/tenant-identity-storage/spec.md) remain binding without changed requirements. Dependencies: 006 and 008 Done; 013 foundation delivered but story In Review, with real endpoint evidence supplied here.

Owning references: [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [accounts/intake](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md), [demo reset handoff](../2026-11-04-demo-seed-and-reset/design.md#handoff-to-022), and [New batch mock](../../../../mocks/index.html) / [walkthrough](../../../../mocks/README.md). Frontend delivery belongs to 054; scanning/type validation to 023; normalization to 024; client intake to 027–033; analysis and payment authority are outside this change.
