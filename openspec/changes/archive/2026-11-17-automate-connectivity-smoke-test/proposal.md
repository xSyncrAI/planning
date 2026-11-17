# Proposal

## Why

[xSyncrAI-060](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-060--automate-the-three-service-connectivity-smoke-test) needs repeatable acceptance of the delivered three-service diagnostic. Existing component tests mock HTTP, and Compose verification exercises the frontend proxy without executing React; neither supplies the complete one-command browser, database, migration and failure check.

## What Changes

- Provide one documented local smoke command with isolated disposable Compose resources and real Chromium interaction at `/diagnostics`.
- Assert the actual React → application API → workflow diagnostic result and correlation, visible dependency failures, and recovery without response mocking.
- Explicitly initialize the owned database, assert all three migration histories match checkout heads, and verify restricted database access independently of liveness.
- Exercise workflow, application and PostgreSQL outages with bounded checks and truthful stage results; clean up only owned resources on success, failure or interruption.
- Document prerequisites, scope, failure output and evidence. Keep existing developer launchers and broader environment verification available.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `demo-connectivity`: add automated browser smoke acceptance, database/migration gates, dependency isolation and bounded disposable execution requirements.

## Impact

Expected areas: a dedicated launcher under `scripts/`, lifecycle helpers under `localdev/`, a dedicated Playwright entry under `frontend/acceptance/`, and root/local development documentation. Reuse existing Compose images, migration tooling and pinned Playwright dependency; do not change released HTTP contracts or add product endpoints. Sources: [local environment](../../../../localdev/README.md), [database lifecycle](../../../../database/README.md), [existing browser harness](../../../../localdev/acceptance/README.md).

044 is complete and unchanged. Its separate business graph, production reconciliation, model calls, durable jobs, account lifecycle and intake acceptance are outside this change. The diagnostic remains credential-free and database-independent; the overall smoke result additionally requires database readiness.
