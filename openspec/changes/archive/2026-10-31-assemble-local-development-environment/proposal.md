# Proposal

## Why

xSyncrAI-007 needs a reproducible local environment for the three delivered applications and the dependencies required by upcoming account and intake stories. The existing host launcher proves synchronous diagnostic connectivity but does not assemble persistent PostgreSQL, local mail, scanning, or evidence storage.

## What Changes

- Add container builds and root Compose orchestration for the React UI, application API, workflow API, PostgreSQL, Mailpit, and a scanner, with private networking and loopback-only published ports.
- Provide persistent database, evidence/quarantine, and scanner-signature volumes, private local configuration, explicit database initialization using 006 tooling, and documented lifecycle commands.
- Preserve the current synchronous credential-free diagnostic and existing host launcher. Do not implement synchronous business reconciliation or background jobs.
- Clarify 007 acceptance to defer application sync-worker activation to 039 and durable workflow-worker activation to 045. This follows the exploration decision to keep the current diagnostic synchronous; the target business architecture still uses workers.
- Verify real Compose connectivity, dependency readiness, persistence, SMTP capture, scanner operation, and failure reporting in an isolated verification project.

## Capabilities

### New Capabilities

- `local-development-environment`: Reproducible local orchestration, dependency setup, persistence, network exposure, lifecycle operations, and truthful diagnostic verification.

### Modified Capabilities

None. Existing independent startup, synchronous demo contracts, and explicit database lifecycle requirements remain unchanged.

## Impact

Implementation will add Dockerfiles/build exclusions, root Compose configuration and local setup/verification tooling, plus focused documentation updates. It uses the existing service lockfiles, Vite API proxy, and database initialization tooling; it does not introduce new public business endpoints. The current checkout supplies build contexts; separate-repository/sibling checkout support remains a documented future adaptation.

Story mapping: [007 acceptance](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-007--assemble-the-local-development-environment), [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [local mail/intake](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md), and [006 database setup](../../../../database/README.md). All four prerequisite stories are Done. Account/session transport policy remains 009, upload scanning enforcement remains 023, workers remain 039/045, and full graph acceptance automation remains 060. This proposal does not deploy to or alter the existing persistent developer database.
