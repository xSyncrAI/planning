# xSyncrAI frontend

React, TypeScript, Vite, and Material UI foundation for **xSyncrAI-002**.
This application currently provides a responsive navigation shell and placeholder
pages. Business features are not implemented. Overview provides a local diagnostic connection through the application API to the workflow demo.

## Setup

Use **Node 24 LTS** (24.19.0 or newer within major 24) and npm. The supported
range is declared in `package.json`; `.nvmrc` selects major 24 for version-manager
users. If using nvm, run `nvm install` then `nvm use` from this directory.
The lockfile pins the installed dependency graph.

From the repository root:

```bash
cd frontend
node --version
npm ci
npm run dev
```

Open http://127.0.0.1:5173. No backend, database, API keys, or environment file is
required for the navigation shell; the optional diagnostic requires both APIs. Run commands from `frontend/`. If a port is occupied, select one explicitly:

```bash
npm run dev -- --port 5174 --strictPort
```

## Commands

```bash
npm run typecheck
npm run lint
npm run test
npm run check
npm run build
npm run preview
```

- `check` runs TypeScript checks, Oxlint, and non-watch Vitest tests.
- `build` checks TypeScript and generates the production assets in `dist/`.
- `preview` serves the build locally at http://127.0.0.1:4173 after `build`.
- Both local servers bind to loopback; stop with Ctrl+C.
- `node_modules/` and `dist/` are ignored; keep `package-lock.json` in version control.

The scaffold uses the official Vite React TypeScript template's Oxlint setup,
Material UI with Emotion, and React Router's declarative routing. There are no paid
MUI components, authentication guards, or domain state stores. A small application API client supports the connectivity diagnostic.

## Routes and layout

| Route | Placeholder |
| --- | --- |
| `/overview` | Overview |
| `/review` | Review queue |
| `/batches` | Batches |
| `/clients` | Client requests |
| `/evidence` | Evidence library |
| `/evaluation` | Evaluation |

`/` redirects to Overview. Unknown routes show a recovery link to Overview.
The shared route manifest keeps labels, headings, and navigation consistent.
Every destination is explicitly marked **Not implemented**, with no sample counts,
processing results, authenticated identities, or working business actions.

The shared theme uses navy navigation, a restrained warm accent, and system fonts.
Desktop navigation is persistent; below the MUI `md` breakpoint it becomes a
keyboard-accessible temporary drawer. Escape dismisses the drawer and returns
focus to its trigger. Selecting a destination closes it. Current links expose
`aria-current="page"`; focus indicators and a skip-to-content link support keyboard use.

Direct links and refresh work with Vite development and local preview servers.
A future hosted server must return `index.html` for frontend routes. Vite preview
is for local build verification, not a production hosting plan.

## Verify

Automated tests cover route placeholders, the root redirect, current navigation,
unknown-route recovery, desktop navigation, and mobile menu selection/Escape/focus.
For browser verification, visit all routes on both dev and preview, refresh a nested
URL, use back/forward, then check keyboard controls and a 390px viewport for overflow.

The [task record](../tasks/xSyncrAI-002.md) tracks implementation evidence and the
[OpenSpec change](../openspec/changes/archive/2026-10-27-scaffold-react-ui/proposal.md) defines scope.
The separate [HTML mock](../mocks/index.html) remains a design reference and contains
simulated business interactions that this scaffold does not implement.

## Three-service connectivity demo

**Quick start:** after installing all three services’ dependencies, run `./scripts/dev.sh` from the repository root (or `bash scripts/dev.sh`). Open the printed URL and press Ctrl+C in that terminal to stop everything. See [launcher instructions](../README.md#run-all-three-services-for-manual-testing). The separate-terminal instructions below remain useful when testing individual dependency failures.

Overview retains its business placeholder and adds a **Development connectivity** panel. Click **Run demo** to send a message through the application API to the real LangGraph demo and back. The panel displays only validated diagnostic results; all business features remain unfinished. No request runs on page load and the shell still works with both APIs stopped.

Start each application in a separate terminal. From this repository root, use the Python environments described in the [backend](../backend/README.md) and [workflow](../agentic-workflow/README.md) READMEs (Python 3.13, Poetry 2.x, and locked installs):

```bash
# Terminal 1
cd agentic-workflow
source .venv/bin/activate
make start
```

```bash
# Terminal 2
cd backend
source .venv/bin/activate
make start
```

```bash
# Terminal 3 — use the supported Node 24 runtime
cd frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173/overview`. Submit `  Hello   xSyncrAI  ` and expect `Hello xSyncrAI`, a request UUID, workflow version `demo-v1`, and the two executed steps. A new UUID is generated for every submission. The pending state prevents duplicate submission; a retry clears old success. Stop the workflow and submit again to see an error instead of successful processing. Stop the backend to see an application-unavailable error; navigation remains usable.

The browser calls only `/api/v1/demo-runs`. Vite proxies `/api` (without rewriting the prefix) to `http://127.0.0.1:8000` in **both development and built preview**. The application API calls the workflow on 8001; its address is never sent to the browser. No wildcard CORS is required.

For preview, stop the dev server and use:

```bash
npm run build
npm run preview
```

Open `http://127.0.0.1:4173/overview` and repeat the same test. These proxies are local tooling; hosted deployments will need explicit routing.

To use different API ports, start workflow with `make start PORT=8002`, backend with `SYNCRAI_WORKFLOW_BASE_URL=http://127.0.0.1:8002 make start PORT=8081`, and frontend with:

```bash
SYNCRAI_DEV_API_TARGET=http://127.0.0.1:8081 npm run dev
# Or, after building:
SYNCRAI_DEV_API_TARGET=http://127.0.0.1:8081 npm run preview
```

`SYNCRAI_DEV_API_TARGET` is a Vite-config process variable, not a browser `VITE_*` setting; restart the local server after changing it. Use a loopback HTTP origin for local overrides.

The browser aborts after 10 seconds; the application's default upstream deadline is 5 seconds. Raising the backend timeout beyond 10 seconds can still cause the browser to time out first. Aborting a request does not guarantee stopping graph execution. The demo has no model calls, stored history, database, durable queue, reconciliation, or authentication. It is intended for local loopback use.

Run `npm run check` and `npm run build` for UI checks. The full future environment/database smoke test remains story 060. Scope and evidence: [xSyncrAI-004](../tasks/xSyncrAI-004.md).

## Compose environment

See the [local Compose guide](../localdev/README.md) for container builds, persistent dependencies, private configuration, explicit initialization, and disposable verification. Compose runs built images; rebuild after source changes. The existing host setup remains available for development with hot reload.

## HTTP contracts

See the [HTTP contract guide](../docs/architecture/xSyncrAI-HTTP-Contracts.md) for live Swagger schemas, reviewed contract release 1.0.1, transport correlation, planned business components, and independent/aggregate contract checks. Normal checks verify local released artifacts; checking never rewrites a snapshot.
