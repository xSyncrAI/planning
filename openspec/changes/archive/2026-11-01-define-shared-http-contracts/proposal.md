# Proposal

## Why

xSyncrAI-008 needs stable HTTP agreements before accounts, intake, case APIs, and pipeline work proceed independently. Today's synchronous demo has manually duplicated models and partial error documentation, while story 016 still awaits HTTP alignment for identities, decimal values, state dimensions, and intake retries.

## What Changes

- Publish deterministic, versioned OpenAPI snapshots for the delivered application/workflow APIs, documenting actual non-success responses without changing demo response bodies.
- Define reusable contract-only business schemas for IDs, revisions, exact decimal strings, case/check states, evidence references, analysis metadata, errors, and retry identity; label them separately from implemented endpoints.
- Add correlation-header generation/propagation to the current HTTP round trip while keeping operation IDs, retry keys, and transport correlation distinct.
- Establish error/status, timeout, idempotency, versioning and conservative compatibility conventions, plus service/consumer checks and a documented release/update command.
- Produce an explicit 008-to-016 alignment mapping for M2/M7/M9. Do not claim another story owner's approval or mark 016 complete.

## Capabilities

### New Capabilities

- `shared-http-contracts`: Versioned publication, compatible consumption, common transport/error conventions, exact scalar representations, and live request correlation.
- `business-api-contracts`: Reusable case/check state, evidence/analysis identity, and scoped mutation retry semantics for future business endpoints.

### Modified Capabilities

None. Existing demo body/status guarantees, independent service startup, storage semantics, and service ownership remain intact. New headers and explicit response documentation are additive.

## Impact

Story [008](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-008--define-shared-http-contracts-and-errors); dependencies 004 and 005 are Done. Implementation affects service contract models/OpenAPI metadata and correlation plumbing, frontend HTTP headers/consumer checks, release/check tooling, and focused documentation. Canonical releases live under `backend/contracts/`; other applications consume local released artifacts without Python imports across services or a new shared-code repository.

The [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [accounts/intake design](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md), maintained storage specs, and [fixture contract §17.5](../../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md#175-owner-decisions-and-remaining-alignment) govern alignment. This change does not implement protected business routes, authentication/session transport (009), parsing, reconciliation/graph nodes (043), durable jobs/workers (039/045), decision enforcement, database migrations, or a full endpoint catalogue. Planned schemas and semantic examples are not runtime feature acceptance.
