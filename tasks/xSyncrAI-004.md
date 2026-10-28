# xSyncrAI-004 — Connect the three applications

| Field | Value |
| --- | --- |
| Status | Done |
| Phase / scope | Phase 1 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner / estimate | Unassigned / Unestimated |
| Dependencies | xSyncrAI-001, xSyncrAI-002, xSyncrAI-003 |
| OpenSpec change | [connect-three-applications](../openspec/changes/archive/2026-10-28-connect-three-applications/proposal.md) — archived October 28, 2026 |

## Objective and delivered approach

Deliver the [backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-004--connect-the-three-applications): a React request passes through the application API to the workflow service over HTTP and returns a correlated result.

Reuse the existing real LangGraph diagnostic from 003. Delivered a Development connectivity panel alongside Overview's business placeholder, retaining the existing navigation. Use an application diagnostic endpoint, local frontend proxy, bounded timeouts, response/correlation validation, and explicit failure states. Retain independent startup and process-only liveness.

Integration does not satisfy the later database, authentication, durable processing, business pipeline, or broad smoke-test stories. The Redux acceptance discrepancy recorded in [002](xSyncrAI-002.md) remains separate; this proposal uses local panel state.

## Planning artifacts

- [Proposal](../openspec/changes/archive/2026-10-28-connect-three-applications/proposal.md)
- [Diagnostic behavior](../openspec/changes/archive/2026-10-28-connect-three-applications/specs/demo-connectivity/spec.md)
- [Workspace presentation refinement](../openspec/changes/archive/2026-10-28-connect-three-applications/specs/workspace-navigation/spec.md)
- [Technical design](../openspec/changes/archive/2026-10-28-connect-three-applications/design.md)
- [Implementation checklist](../openspec/changes/archive/2026-10-28-connect-three-applications/tasks.md)

## Verification and delivery — October 28, 2026

Implemented the Overview connectivity panel and application-owned HTTP relay to the existing real LangGraph demo. Both local Vite modes proxy browser requests through the application API; neither the browser nor backend imports workflow code. Added validated settings/contracts, lifespan-managed HTTP client, finite phase/overall deadlines, bounded response reads, correlation/content validation, and generic dependency failures. Existing health routes and business placeholders remain independent.

| Check | Recorded result |
| --- | --- |
| Backend formatting/lint and tests | Ruff passed; 55 tests passed (including prior scaffold tests) |
| Fresh backend locked install | Passed in disposable `/tmp/xsyncrai-004-clean-uwejny44`; 55 tests passed on Python 3.13.18 |
| Lock validation | `poetry check --lock` passed; HTTPX promoted from development to runtime, no package-version upgrades |
| Frontend clean install | `npm ci --offline` passed under temporary Node 24.19.0; no vulnerabilities reported |
| Frontend checks/build | TypeScript, Oxlint, all 27 tests, and production build passed |
| Real browser development run | `make start` in workflow/backend, `npm run dev` in frontend; UUID `3bb5d1c9-a715-4ac2-8475-0ddf949148bc`, normalized `Hello xSyncrAI`, `demo-v1`, both steps displayed |
| Real browser built preview | `npm run build` then `npm run preview`; UUID `b95c1715-20d5-4909-abdc-70c61c46b427` and the same actual graph output displayed |
| Dependency failures | Stopped workflow produced visible unavailable error and cleared old success; stopped backend produced visible unreadable/proxy error. Batches navigation remained usable |
| Alternate ports | Workflow `make start PORT=8002`, backend `SYNCRAI_WORKFLOW_BASE_URL=http://127.0.0.1:8002 make start PORT=8081`, preview `SYNCRAI_DEV_API_TARGET=http://127.0.0.1:8081 npm run preview`; browser UUID `e0001364-b3be-49fb-a3f7-1ad093dde051` succeeded |
| Liveness with workflow stopped | On 8081, health/live/docs/OpenAPI stayed HTTP 200 while POST returned correlated 503 `workflow_unavailable` |
| Keyboard and 390px layout | Menu opened with Enter, Escape restored trigger focus; Tab/Enter submitted successfully (UUID `746f3706-3a85-4151-8b6c-5227b368c9c9`); document width and viewport both 390px |

Browser runs used actual services, without request interception. Chrome automation intermittently timed out on background tabs; fresh/foreground tab verification completed. Temporary viewport was reset and all servers started for verification were stopped. Package/network/loopback permissions were used for installation and live checks; existing user environments and unrelated pending changes were preserved.

Advisories: Vite reports a bundle above 500 kB; npm leaves the optional fsevents install script unapproved; Poetry's legacy metadata and the clean environment's Starlette TestClient report deprecation warnings. These did not prevent checks, live routing, or acceptance. No production security, database readiness, persistence, cancellation guarantee, or business processing is claimed. The prior Redux discrepancy in 002 remains separate.

## Review handoff

The implementation and evidence are ready for user review. The active OpenSpec change is retained. No archive, Git commit, or push was performed. Service READMEs contain reproducible startup, curl, failure, and alternate-port instructions. Detailed implementation checkboxes remain in OpenSpec rather than being copied here.

Final verification: all 12 OpenSpec tasks checked; strict change validation, backlog generation check, all planning/service README local links, and `git diff --check` passed. Compared all 68 JSON story records with HEAD: only xSyncrAI-004 status changed, to In Review. No listeners remained on verification ports 8000/8001/8002/8081/5173/4173.

## Manual-testing convenience follow-up

At the user’s request after apply, added `scripts/dev.py` to launch the three existing services together with prerequisite/port checks, matched local HTTP targets, separate temporary logs, readiness checks, and process-group cleanup on Ctrl+C or service failure. The root README documents one-command startup; this supersedes the design’s earlier exclusion of a root launcher for this explicitly requested follow-up only. It adds no Compose/database orchestration or story 060 completion claim.

Launcher verification: unsupported-Node prerequisite error, occupied-port refusal, actual HTTP round trip through the launched Vite proxy, Ctrl+C cleanup, and unexpected-workflow-exit cleanup were checked. The latter stopped the remaining launcher-owned services and returned nonzero. Ruff lint/format and documentation link checks passed. All temporary verification processes were stopped; no dependency installation is performed by the launcher.

Shell entry point: `scripts/dev.sh` selects a supported Node 24 from PATH or Homebrew, selects an available Python launcher, resolves the checkout from its own location, and execs `dev.py` with forwarded arguments. It performs no installations or shell-profile changes.

## User review and completion — October 28, 2026

The user ran the application locally and supplied a screenshot confirming a successful diagnostic round trip: request ID `3d6f4b9f-a51d-4ac6-a936-e0317c43e0ce`, normalized message `Hello xSyncrAI`, workflow version `demo-v1`, and executed steps `normalize_message → build_result`. The user then requested task completion. Marked xSyncrAI-004 Done in the task, index, and JSON-backed backlog. All 12 OpenSpec implementation tasks were already complete. The change remains active and ready for archival; no commit, push, or archival was requested or performed by this completion update.

## Archive record — October 28, 2026

After the user’s successful manual review and completion request, archived `connect-three-applications` through the xSyncrAI/OpenSpec workflow. All four planning artifacts and 12 implementation tasks were complete. Created the maintained [demo-connectivity specification](../openspec/specs/demo-connectivity/spec.md) with six requirements and merged the Honest scaffold presentation change into [workspace-navigation](../openspec/specs/workspace-navigation/spec.md), preserving its purpose and unrelated requirements. Strict validation passed for all five maintained specifications.

The archive preserves all change artifacts and `.openspec.yaml`. Updated task and backend README links; retained verification evidence and Done status. No application code, user-running services, commit, or push was changed by archival.
