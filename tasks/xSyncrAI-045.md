# xSyncrAI-045 — Implement durable workflow jobs and leases

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-006, xSyncrAI-044 (Done) |
| OpenSpec change | [implement-durable-workflow-jobs](../openspec/changes/implement-durable-workflow-jobs/proposal.md) |

## Objective and delivered scope

Deliver the [backlog story](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-045--implement-durable-workflow-jobs-and-leases). The user accepted the exploration recommendation and requested proposal/apply on November 18, 2026: execute the existing credential-free 044 graph first. The [design](../openspec/changes/implement-durable-workflow-jobs/design.md), [persistence delta](../openspec/changes/implement-durable-workflow-jobs/specs/analysis-persistence/spec.md), [environment delta](../openspec/changes/implement-durable-workflow-jobs/specs/local-development-environment/spec.md) and [completed checklist](../openspec/changes/implement-durable-workflow-jobs/tasks.md) own the detailed decisions and acceptance.

Implemented authenticated, bounded durable submission/status with immutable replay, payload conflicts and sanitized attempt evidence; a separate supervisor/child consumer; and wf_0002 guarded recovery/retry/observation transitions with frozen catalog verification. Claims commit before execution, 60-second leases renew independently every 20 seconds, and every write checks current ownership/expiry, including expiry while waiting for a row lock. Transient retries wait 5/15 seconds; three executions maximum retain the six-dispatch and 180-second execution limits. Review/fallback completes; permanent/deadline failures terminate. Crash observations remain explicitly incomplete.

Configured Compose runs one real workflow worker with runtime-only credentials; readiness, preserved private exports, ordinary retention and demo reset quiescence include the worker. Additive HTTP candidate 7.3.0 and independent consumer copies are published locally; historical releases and wf_0001 are unchanged. See [operation and verification commands](../agentic-workflow/README.md#durable-skeleton-jobs-045).

## Verification

Passed November 18–19, 2026 (local session crossed UTC midnight):

- Workflow `make check POETRY=.venv/bin/poetry`: formatting/lint, **372 tests** and independent consumer contracts passed.
- `agentic-workflow/.venv/bin/python -m database.verify_workflow`: disposable baseline upgrade, incompatible-limit preflight rollback, downgrade/catalog parity, concurrent replay/claims, locked-row skipping, role/input isolation, bounded retries/exhaustion, all four lock-wait expiry fences, real HTTP/child completion, API persistence and blocked-child renewal/termination passed.
- `backend/.venv/bin/python -m database.verify`: **61 checks** passed, including independent 005 baseline parity, current-head upgrades, account/intake regressions and capability isolation. Baseline verification explicitly pins wf_0001 before forward upgrade.
- `backend/.venv/bin/python -m pytest localdev/tests -q --tb=short`: **338 tests** passed, including worker reset stop/journal coverage. Process-lock tests required execution outside the restricted process-inspection sandbox.
- `backend/.venv/bin/python -m localdev.workflow_smoke`: **9 stages** passed on the final images, including authenticated completion, restart retention, private mounts, worker readiness outage, controlled transient/crash/exhaustion recovery, diagnostic compatibility and owned cleanup. [Report](../output/workflow-smoke/xsyncrai-smoke-3d4e0170a1874b43.json).
- `./scripts/connectivity-smoke.sh`: **9 stages** passed, including real React → API → workflow success, API/workflow/database outages, recovery and owned cleanup. [Report](../output/connectivity-smoke/xsyncrai-smoke-999d29bec74b40ce.json).
- Aggregate HTTP contracts, strict OpenSpec validation, backlog consistency, changed-document link targets and diff whitespace passed. Only 045's backlog status changed; task/index agree.

## Limitations and review handoff

Results retain 044 demonstration/stub limitations and false clearance eligibility. Orchestration of 046–049, application submission/import 038/039, production clearance, manual-retry UI, node checkpoints and payment remain outside this slice. The internal bearer principal is a trusted local service/operator capability across organizations; it is not a browser/owner credential. No live provider calls were used. Fault injection and cleanup were confined to harness-owned resources; existing developer/demo data was not reset.

All 15 implementation tasks are complete. User review is pending; no commit, push, specification sync or archive was performed. Review the authenticated synthetic walkthrough and evidence before requesting finalization.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
