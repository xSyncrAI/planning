# Proposal

## Why

xSyncrAI-069 still needs an executable acceptance gate for the delivered owner application before final review and demo rehearsal. Existing feature runners provide substantial evidence, but do not yet produce one current-build result proving the connected intake-to-review journey, complete coverage and reliable isolated cleanup.

## What Changes

- Add one documented, credential-free-by-default local acceptance command with bounded sequential stages and a machine-readable run report.
- Connect real synthetic intake, durable processing, progress, queue/overview navigation, correction, explicit rerun, decisions and retained history in a browser journey.
- Reuse account, evidence, matching/PDF, Evaluation and recovery runners; classify real-service, seeded, mocked and historical evidence accurately.
- Add a complete story/scenario coverage manifest, current source/build/schema identity, isolated evidence destinations and failure/interruption cleanup assertions.
- Cover completed 077, treating Done/In Review as delivered. Keep 064 held-out execution independent; test Evaluation with labeled development reports.
- Preserve 060 quick smoke. Exclude unfinished client journeys, stretch features and 065 full-MVP demonstration; new paid calls are outside default acceptance.

## Capabilities

### New Capabilities

None. This change implements verification tooling for existing product contracts.

### Modified Capabilities

None. `skip_specs: true` explicitly applies: application behavior, HTTP contracts, business rules and maintained specification requirements are unchanged. Acceptance scenarios and tooling criteria are defined in design and tasks, following the 063 tooling precedent.

## Impact

Story: [xSyncrAI-069](../../../../tasks/xSyncrAI-069.md); acceptance: [backlog](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-069--automate-first-prototype-acceptance-verification).

Expected implementation areas: `scripts/`, `localdev/`, `frontend/acceptance/`, focused harness tests and setup documentation. Reuse existing Python environments, Docker/Compose, PostgreSQL, Mailpit, ClamAV, Node 24 and pinned Playwright Chromium. No new runtime dependencies, migrations or production routes are planned. Existing 064 working-tree changes must remain untouched. Product defects discovered by acceptance must be reported and fixed under their existing contracts; material contract/scope changes require plan revision.
