# xSyncrAI frontend

React, TypeScript, Vite, and Material UI foundation for **xSyncrAI-002**.
This application currently provides a responsive navigation shell and placeholder
pages. Business features and backend connections are not implemented.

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
required. Run commands from `frontend/`. If a port is occupied, select one explicitly:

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
MUI components, API clients, authentication guards, or domain state stores.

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
