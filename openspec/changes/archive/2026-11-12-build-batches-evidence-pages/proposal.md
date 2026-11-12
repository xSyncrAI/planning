# Proposal

## Why

xSyncrAI-054 needs a persistent owner intake experience: the backend can admit, validate, finalize and serve evidence, but Batches and Evidence library remain placeholders and collection browsing APIs are missing. This change makes those delivered controls usable without claiming reconciliation outcomes.

## What Changes

- Implement mock-aligned React/Material UI Batches, batch detail and Evidence library pages backed by authorized persisted data.
- Add bounded organization-scoped batch and document listing APIs, including an optional batch filter for evidence.
- Support batch creation, PDF/CSV/TXT/EML uploads, honest transfer and validation feedback, explicit finalization with failed-file exclusion, and safe original-evidence opening/download.
- Preserve current role, CSRF, tenant, idempotency and session invalidation rules.
- Apply the user-approved mock adaptation: Create batch → Upload → Monitor validation → Finalize intake → Browse/open evidence. Replace sample-run/case actions with intake actions; ready means intake finalized.
- Exclude case creation/navigation, reconciliation, workflow dispatch, client intake, evidence correction/deletion, and payment decisions.

## Capabilities

### New Capabilities

- `owner-intake-workspace`: Persistent batch/evidence browsing and the guarded browser intake lifecycle.

### Modified Capabilities

- `owner-evidence-intake`: Add bounded authorized collection inspection for batches and admitted evidence.
- `workspace-navigation`: Replace the blanket placeholder requirement with delivered Batches/Evidence destinations while retaining honest placeholders elsewhere.

## Impact

Story: [xSyncrAI-054](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-054--build-batches-and-evidence-library-pages). Dependencies: 022/023/025 In Review; 027/051 Done. Dependency review remains pending and is not waived by planning.

Affects frontend routes, API clients, session integration, intake pages and tests; backend intake read queries/routes and tests; shared OpenAPI release/copies and service documentation. Existing mutation and content endpoints retain their semantics. Inspect existing database indexes/grants and add an explicit migration only if collection query permissions/performance require one.

References: [mock](../../../../mocks/index.html), [mock walkthrough](../../../../mocks/README.md), [intake API](../../../../backend/INTAKE.md), [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [accounts/intake](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md). The mock's Batches, New batch/progress and Evidence library guide appearance; fixed sample results are simulation mechanics.
