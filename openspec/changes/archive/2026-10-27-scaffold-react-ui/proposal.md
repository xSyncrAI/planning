# Proposal

## Why

xSyncrAI-002 needs a real frontend foundation before business pages and service integration can be implemented. The existing HTML mock demonstrates design ideas but does not provide a React application or implemented business functionality.

## What Changes

- Scaffold a locally runnable React, TypeScript, Vite, and Material UI application with reproducible installation and build/check commands.
- Introduce a shared themed shell with xSyncrAI branding, responsive navigation, and six placeholder destinations: Overview, Review queue, Batches, Client requests, Evidence library, and Evaluation.
- Provide URL-based navigation, active-page indication, direct-link/refresh behavior, and an understandable unknown-route page.
- Clearly identify placeholder screens without presenting fabricated business data, processing results, or successful actions.
- Record task progress and verification in `tasks/xSyncrAI-002.md`, linking the OpenSpec implementation checklist.

## Capabilities

### New Capabilities

- `workspace-navigation`: Responsive workspace shell, navigable placeholder destinations, route handling, and honest scaffold presentation.

### Modified Capabilities

None. The existing application-api-runtime capability is unaffected.

## Impact

Proposed implementation home is `frontend/` alongside the current `backend/`, with its own package manifest, lockfile, source, tests, and README. This local layout does not replace the planned future `syncrai-web` repository boundary. Package versions and supported Node runtime will be selected and locked during implementation using compatible official tooling.

No backend changes, API calls, authentication, client upload flow, business tables, case decisions, reconciliation, evaluation metrics, paid MUI components, mock port, or repository extraction are included. Detailed page stories remain later work; the HTML prototype remains available as a separate design reference.
