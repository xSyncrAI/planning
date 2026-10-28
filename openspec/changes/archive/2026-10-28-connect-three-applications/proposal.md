# Proposal

## Why

xSyncrAI-001–003 provide independent scaffolds, but no browser action proves that the application API can invoke the workflow service and return a correlated result. xSyncrAI-004 establishes that HTTP boundary before database and business-feature work.

## What Changes

- Add a clearly labeled Development connectivity panel to Overview, retaining the business placeholder and all six navigation destinations. Placement is a proposed default from exploration, not a previously confirmed product decision.
- Send a bounded sample message through a new application API diagnostic endpoint to the existing real LangGraph demo; show only an actual validated result or an explicit error.
- Preserve the request UUID across UI, application API, and workflow; reject malformed or mismatched upstream results.
- Add configurable workflow HTTP access, finite timeouts, and bounded failure handling without making workflow availability a prerequisite for API startup or liveness.
- Provide local frontend proxy configuration, focused verification, and three-terminal startup instructions.
- Keep business pages, authentication, PostgreSQL, persistent jobs, model calls, repository extraction, Redux adoption, and broad environment orchestration outside this change. Stories 008, 039, 045, and 060 retain their broader scope.

## Capabilities

### New Capabilities

- `demo-connectivity`: Validated, correlated diagnostic round trips through the application API to the workflow, with truthful browser states and local verification.

### Modified Capabilities

- `workspace-navigation`: Allow an explicitly labeled diagnostic action and real diagnostic results alongside the Overview business placeholder, while retaining honest scaffold presentation and independent startup.

## Impact

Planned implementation touches `backend/` (request/result contracts, HTTP client/lifecycle, settings, route, runtime HTTP dependency/lockfile, tests), `frontend/` (Overview panel, client, dev/preview proxy, behavior tests), and their READMEs. Reuse `agentic-workflow/` unchanged unless implementation reveals an approved contract defect. Do not import one service's Python modules into the other.

The task record is [xSyncrAI-004](../../../../tasks/xSyncrAI-004.md). Source acceptance is [backlog JSON](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.json); service boundaries and durable-processing exclusions follow the [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md). No existing endpoint contract is removed. The workspace specification is refined to distinguish diagnostic evidence from unimplemented business functionality.
