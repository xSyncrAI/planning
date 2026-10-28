# Design

## Context

See [proposal](proposal.md) for motivation and [demo connectivity specification](specs/demo-connectivity/spec.md) for observable behavior. The current backend factory registers only health routes and has no runtime HTTP client. HTTPX is currently a backend development dependency. The workflow already exposes validated synchronous `/internal/v1/demo-runs`; reuse it without changing its graph or worker. The frontend maps six routes to `PlaceholderPage`, with no API client or proxy. Existing navigation tests explicitly require honest placeholders. This change refines only that presentation requirement; independent startup/liveness remain intact.

## Goals / Non-Goals

**Goals:** Prove the actual three-service round trip with bounded request lifetimes, explicit failures, and testable HTTP boundaries. Preserve separate service packages and environments.

**Non-Goals:** No shared Python package/repository, durable run API, database, authentication, CORS-based direct workflow access, model calls, or Redux adoption. Keep story 008's comprehensive shared contracts and 060's environment orchestration separate. The added Redux wording in 002 is an unresolved earlier scope discrepancy, not an implicit dependency to implement here.

## Decisions

### 1. Reuse the synchronous diagnostic graph

Browser POST `/api/v1/demo-runs` -> application POST `/internal/v1/demo-runs` -> existing LangGraph -> application -> browser. Keep the workflow's current request/result shapes. The application owns small local Pydantic models, not imports from `agentic-workflow/src`. Verify compatibility with workflow examples and live evidence; a shared package would undermine independent services before story 008 defines released snapshots.

The frontend creates a UUID with `crypto.randomUUID()` on submit. IDs are correlation only, not idempotency keys; each user retry creates a fresh ID. Normalize the validated UUID representation consistently before comparisons. Validate downstream result fields, strict message normalization, ordered steps, and expected request/message correspondence before returning success. The UI also validates the response shape, correlation, and normalized message before displaying it. Validation here is diagnostic-specific, not a universal API error framework.

### 2. Use a bounded asynchronous HTTP client

Promote HTTPX to backend runtime dependencies and update the lockfile during apply. Create one `httpx.AsyncClient` in FastAPI lifespan, close it on shutdown, and inject a replaceable transport/client boundary for tests. The async diagnostic route awaits the client; health behavior remains unchanged. No eager connection check on startup, no automatic retries, redirects disabled, and no user-supplied workflow destination.

Add `SYNCRAI_WORKFLOW_BASE_URL` (default `http://127.0.0.1:8001`) and `SYNCRAI_WORKFLOW_TIMEOUT_SECONDS` (default 5.0). Validate HTTP(S), host, no credentials/query/fragment, no extra base path beyond `/`, and a finite positive timeout. Process overrides file values as with existing settings. A per-request timeout of five seconds applies to HTTP phases; additionally cap the entire upstream operation at that value using an overall async deadline. This prevents a slow stream from keeping the request alive indefinitely. Test the injected client and deadline without real sleeps.

A request body/response with the bounded message contract is small. Cap upstream response accumulation at 64 KiB; an oversized body is an invalid response. Avoid reading arbitrary unlimited bodies before validation, including failure bodies. Use environment-independent local routing (`trust_env=False`) to prevent developer proxy variables from redirecting internal traffic.

### 3. Map failures at the application boundary

| Condition | Application status / code |
| --- | --- |
| Invalid incoming request | 422, existing FastAPI validation shape; no dispatch |
| Connection/network transport failure | 503 / `workflow_unavailable` |
| HTTPX timeout or overall deadline | 504 / `workflow_timeout` |
| Upstream non-200, including redirect/422/500 | 502 / `workflow_failed` |
| Upstream 200 with oversized/malformed/invalid/mismatched result | 502 / `workflow_invalid_response` |

For valid requests, return `{"error":{"code":"…","request_id":"<original UUID>"}}`. Do not echo messages, upstream bodies, URLs, or traces in dependency failures. Unexpected application defects remain actual server failures rather than fabricated successes. Existing validation errors may identify invalid fields under FastAPI's current convention; do not claim the full API error format is standardized by this task.

### 4. Add a small Overview panel without replacing the placeholder

Compose Overview's existing placeholder with a separate Development connectivity panel. Keep the six-route manifest and other pages intact. Reuse MUI form/feedback components; local component state is sufficient for idle/loading/success/error. Use accessible labels and status/alert feedback, a constrained input, no automatic request, disabled pending submission, and a clear explanation that this is a local diagnostic, not reconciliation. Clear previous success before dispatch; abort/ignore responses on unmount and prevent stale responses from updating current state.

Use browser `fetch` against relative `/api/v1/demo-runs` with a 10-second browser deadline to exceed the default backend budget; classify non-JSON proxy errors and missing backend as a generic application-unavailable UI error. Validate input before fetch, but retain server validation. An explicitly configured backend timeout above the browser budget may end in a browser timeout; document this diagnostic limitation rather than claiming cancellation stops graph execution.

### 5. Proxy local dev and preview through the frontend server

Configure Vite `server.proxy` and `preview.proxy` for `/api`, default target `http://127.0.0.1:8000`, preserving the `/api` prefix. Read a Vite-config-only `SYNCRAI_DEV_API_TARGET` override for alternate loopback backend ports and document it. This value is not a `VITE_*` browser variable, and the browser receives no workflow URL. Do not add wildcard CORS or a direct frontend-to-workflow call. Preview proxy support must be checked against the installed Vite types and a live preview run during apply. Hosted routing remains future infrastructure.

Start workflow (8001), application (8000), and frontend (5173) in separate terminals through existing service-local commands. Built preview uses 4173. No root orchestration command, database readiness, or migration smoke runner is added here.

### 6. Validate behavior at unit and live boundaries

Backend tests use injected HTTPX transport to assert exact dispatch, validation before dispatch, result contracts, correlation, normalization, failure mapping, body limit, deadline, and liveness without the workflow. Frontend tests use controlled fetch responses for idle/loading/success/failure/retry, no initial call, stale-success clearing, malformed/correlation failures, and navigation regression. These isolate behavior but do not substitute for the live three-service check.

During apply, start all services and trigger the panel in both dev and built preview. Record the real normalized result and UUID propagation; stop workflow and then backend to verify visible failures and preserved navigation. Check an alternate backend/workflow port and keyboard/narrow-screen use. Capture concise evidence in the task record and stop spawned servers afterward.

## Risks / Trade-offs

- Duplicate small models across services -> strict contract tests and live compatibility evidence; full contract release machinery remains 008.
- Local unauthenticated diagnostic endpoint -> label local-only and retain loopback startup defaults; do not claim hosted security.
- Existing frontend wording assumes no integration -> refine only the honest-presentation spec and relevant tests; retain unfinished business behavior.
- Preview routing can differ from dev -> configure and verify both paths explicitly.
- Timeouts do not guarantee cancellation of work already started -> no retries, no business writes, no persistent-job claims.

## Migration Plan

Apply backend configuration/client/route first, then frontend proxy/panel. Update the runtime lockfile and service-local examples/READMEs. No data migration or workflow endpoint change is required. Existing standalone health and navigation continue working when another service is absent. Roll back the added diagnostic route/client/settings and panel/proxy together; retain unrelated pending work and lockfile consistency.

## Open Questions

No blocking product decision remains for this proposed scope. The Overview placement is a reviewable default from exploration; the proposal can be revised before apply. Exact internal helper names and test organization may follow existing conventions without changing the contracts above.
