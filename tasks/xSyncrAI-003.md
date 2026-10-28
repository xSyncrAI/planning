# xSyncrAI-003 — Scaffold the FastAPI workflow service

| Field | Value |
| --- | --- |
| Status | Done |
| Phase / scope | Phase 1 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner / estimate | Unassigned / Unestimated |
| Dependencies | None |
| Reviewed and archived | October 27, 2026 |

## Completion and verification

Delivered the independent FastAPI/LangGraph service, versioned contracts, real deterministic sample graph, synchronous `POST /internal/v1/demo-runs`, and shared one-shot JSON CLI worker.

| Verification recorded October 27, 2026 | Result |
| Clean locked setup | Python 3.13.18 / Poetry 2.5.1 / LangGraph 1.2.18; two disposable environments verified |
| `make check` | Formatting (16 files), Ruff lint, 48 tests passed |
| Live HTTP verification | Ports 8001 and 8002; health, docs, schema, valid result, invalid inputs passed |
| Worker verification | Module and Make commands emitted one JSON result, matching HTTP; failure paths verified in tests |
| `poetry check --lock` | Passed; legacy metadata warnings remain advisory |

The demo normalizes whitespace without model credentials. It provides no persistent queue, recovery, idempotency guarantee, invoice reconciliation, or hosted security. Integration (004), business pipeline (043/044), and durable jobs (045) remain separate. See [service setup and demo contracts](../agentic-workflow/README.md).

## Specifications and history

[Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-003--scaffold-the-fastapi-workflow-service) is maintained from JSON. Detailed requirements, design decisions, and completed implementation checklists remain in OpenSpec rather than being repeated here.

- [Maintained behavior specification](../openspec/specs/workflow-service-runtime/spec.md)
- [Archived proposal](../openspec/changes/archive/2026-10-27-scaffold-agentic-workflow/proposal.md)
- [Archived design](../openspec/changes/archive/2026-10-27-scaffold-agentic-workflow/design.md)
- [Completed implementation checklist](../openspec/changes/archive/2026-10-27-scaffold-agentic-workflow/tasks.md)

All planning artifacts and implementation tasks were complete before user-approved archival. Specifications were synced and strict validation passed. Presentation task tracking remains an earlier snapshot.

The [demo execution specification](../openspec/specs/workflow-demo-execution/spec.md) defines API/worker behavior and failure contracts.
