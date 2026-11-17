# xSyncrAI-060 — Automate the three-service connectivity smoke test

| Field | Value |
| --- | --- |
| Status | Done — reviewed, synced and archived |
| Owner | Unassigned |
| Dependencies | xSyncrAI-004, xSyncrAI-006, xSyncrAI-007, xSyncrAI-008, xSyncrAI-044 (all Done) |
| OpenSpec change | [automate-connectivity-smoke-test](../openspec/changes/archive/2026-11-17-automate-connectivity-smoke-test/proposal.md) |

## Delivered scope

Implement the [backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-060--automate-the-three-service-connectivity-smoke-test) as one local command covering real React diagnostic interaction, explicit migration-head assertions, restricted database readiness, actual dependency outages and recovery, and isolated cleanup.

Exploration confirmed the diagnostic and prerequisites are delivered; existing Compose proxy checks and mocked component tests do not supply complete browser acceptance. 044 remains complete and unchanged. The diagnostic remains database-independent; database readiness is a separate required gate.

The [design](../openspec/changes/archive/2026-11-17-automate-connectivity-smoke-test/design.md) describes delivered disposable Compose resources, pinned host Chromium, parent-owned faults and bounded lifecycle; the [delta](../openspec/changes/archive/2026-11-17-automate-connectivity-smoke-test/specs/demo-connectivity/spec.md) owns scenarios and the [checklist](../openspec/changes/archive/2026-11-17-automate-connectivity-smoke-test/tasks.md) owns implementation progress. No blocking product questions remain.

## Verification and review evidence

Implemented one-command `./scripts/connectivity-smoke.sh` acceptance with real Chromium against built Compose services, exact migration-head comparisons, restricted runtime queries, and actual workflow/API/PostgreSQL outages and recovery. The harness discovers dynamic frontend and restarted API ports; matching account origins are set before API startup. No application contracts, migration sources or 044 behavior changed.

Verified November 17, 2026 on macOS 26.6.2 arm64 with Docker Linux/aarch64:

| Check | Result |
| --- | --- |
| Complete smoke, twice | Exit 0; all browser, migration, database, outage/recovery and owned cleanup stages passed |
| Partial startup fault | Expected exit 1; owned resources removed |
| Interruption fault | Expected exit 130; owned resources removed |
| Unrelated sentinel | Same stopped container ID/status survived successful and fault cleanup; removed separately after verification |
| Local development tests | `backend/.venv/bin/python -m pytest localdev/tests -q`: 337 passed, including 13 focused lifecycle/error-classification checks |
| Python formatting/lint | Ruff passed on all three added Python files |
| Frontend | Typecheck, Oxlint, 127 tests with `npm test -- --maxWorkers=1`, consumer contract checks and production build passed |
| Shared contracts | `backend/.venv/bin/python scripts/contracts.py check` passed |
| Planning/tracking | Strict OpenSpec validation, backlog consistency, documentation links/anchors and diff checks passed |

Sanitized local summaries: [first success](../output/connectivity-smoke/xsyncrai-smoke-94116cb2b78944fc.json), [second success](../output/connectivity-smoke/xsyncrai-smoke-78962a0dc6204bb1.json), [startup fault](../output/connectivity-smoke/xsyncrai-smoke-0fda9588853b4f4f.json), [interruption](../output/connectivity-smoke/xsyncrai-smoke-b64ddfb0330d43f5.json). Summaries are ignored local artifacts with mode 600; checked for credential fields/URLs. Source and focused error-output tests verify generic admin failures without raw driver secrets; private command logs are removed with owned private files, not published.

The initial concurrent frontend run hit timeouts; the complete one-worker rerun passed. Existing wrapper tests require process-inspection access outside the sandbox; the full rerun passed. Early live failures exposed dynamic-port handling and were corrected before both successful runs. The computer shutdown interrupted the session; resumed checks verified completion. Vite retains its existing large-chunk advisory.

Coverage is connectivity acceptance, not full environment/intake/business acceptance. Evidence consumers are disabled only in the harness; scanner/mail checks remain with their broader verifiers. Other architectures are unverified. User subsequently authorized sync and archive; see the archive record below. No commit or push performed.

## Specification sync — November 17, 2026

Synced four smoke-acceptance requirements into maintained [demo-connectivity](../openspec/specs/demo-connectivity/spec.md), preserving its Purpose and all six existing requirements/scenarios. Sync alone does not establish completion; the recorded implementation and acceptance evidence above supports the separately requested archive.

## Review and archive — November 17, 2026

The user requested sync and archive after delivery/review. Verified all four planning artifacts and the CLI count of 9/9 implementation tasks complete, with the recorded two successful real-browser smoke runs and fault-cleanup evidence. Archived the change with its metadata and artifacts preserved; links above point to the actual archive path. Marked only 060 Done in backlog/task/index; 069 remains To Do with its separately agreed first-prototype scope.

Post-sync comparison verified all four additions, all original requirements/scenarios and Purpose preservation. The affected spec and change passed strict validation; all 31 maintained specs passed standard validation. All-spec strict validation reports an existing long-requirement warning in unrelated `workspace-navigation`; it was not modified. Backlog consistency, local links, active-change inventory and diff checks passed. No runtime code changed or acceptance rerun required for this documentation/archive operation. No commit or push performed.
