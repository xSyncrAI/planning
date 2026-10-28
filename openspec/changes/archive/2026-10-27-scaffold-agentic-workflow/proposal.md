# Proposal

## Why

xSyncrAI-003 needs an independently runnable workflow service before application-to-workflow integration begins. Reusing the proven backend scaffold and executing a small real LangGraph graph will establish the service boundary without requiring model credentials or durable job infrastructure.

## What Changes

- Create `agentic-workflow/` from the backend's structural conventions, with Python 3.13, FastAPI, Pydantic, Poetry, its own environment/lockfile, and `langgraph` as a runtime dependency.
- Provide validated workflow-specific configuration, process-health routes, OpenAPI/docs, and loopback startup on port 8001.
- Add versioned request/result contracts and `POST /internal/v1/demo-runs`, executing a bounded, deterministic LangGraph sample synchronously and returning its completed result.
- Provide a one-shot CLI worker entry point that executes the same graph and contracts independently of the HTTP server.
- Test graph execution, HTTP validation/results, CLI behavior, configuration, and startup; record evidence in `tasks/xSyncrAI-003.md`.

## Capabilities

### New Capabilities

- `workflow-service-runtime`: Independent workflow-service configuration, startup, health, API discovery, and developer setup.
- `workflow-demo-execution`: Credential-free sample graph execution through HTTP and a one-shot worker, with versioned contracts and truthful execution/failure semantics.

### Modified Capabilities

None. The existing application-api-runtime and workspace-navigation capabilities remain unchanged.

## Impact

Implementation adds the standalone `agentic-workflow/` package and task/tracking records. It uses the backend as a template, not as an imported runtime dependency, and does not modify backend/frontend behavior. Dependency versions will be selected for Python 3.13 compatibility and locked during implementation.

The user explicitly approved a limited synchronous demo exception to the future durable-analysis architecture. This endpoint is not `/internal/v1/runs`, does not return queued/accepted status, and provides no persistence, polling, idempotency guarantee, or background job processing. The CLI is a one-shot graph runner, not a queue consumer. PostgreSQL durability remains xSyncrAI-045; the business pipeline remains xSyncrAI-043/044. Cross-service connection remains xSyncrAI-004. No real model calls, evidence processing, business decisions, hosted access, or repository extraction are included.
