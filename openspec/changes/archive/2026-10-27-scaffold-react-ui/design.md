# Design

## Context

See the proposal for motivation. No frontend package manifest, Vite configuration, or TypeScript app was found in the checkout. `mocks/index.html` is standalone HTML/JS with six workspace destinations; it is a visual reference, not reusable React code. The architecture selects React/TypeScript/Vite with Material UI and a shared theme. The backend scaffold is independent and its maintained runtime specification needs no modification.

This design establishes the first frontend module boundaries and dependencies, warranting explicit choices before scaffolding.

## Goals / Non-Goals

**Goals:** Small reusable application shell, replaceable placeholder content, one route definition shared by navigation and routing, reproducible commands, and accessible desktop/mobile behavior.

**Non-Goals:** Copy the mock's session state or simulated reconciliation logic, add account identity, build domain screens, or introduce integration abstractions before their contracts exist. Detailed scope exclusions are in the proposal.

## Decisions

1. **Local application home: `frontend/`.** Keep a self-contained package alongside `backend/`, following the current checkout convention. This is a planning assumption for local implementation, not a decision to abandon separate application repositories. Extracting `syncrai-web` later is out of scope.
2. **Vite React TypeScript scaffold with npm.** Use the React TypeScript template, a compatible supported Node LTS, an explicit runtime declaration, and `package-lock.json`. Select compatible package versions at implementation time and verify with a clean `npm ci`; do not assume this machine's Node is supported. Avoid adding another package manager to this project. Provide `dev`, `typecheck`, `lint`, `test` (non-watch), `check`, `build`, and `preview` scripts. Local dev/preview bind to loopback. See the [official Vite setup guide](https://vite.dev/guide/).
3. **Material UI shell and shared theme.** Use ThemeProvider/CssBaseline, AppBar/Toolbar, and a persistent desktop Drawer that becomes a temporary narrow-screen Drawer. Start with the existing mock's navy navigation and restrained accent as direction, using system fonts and theme tokens rather than copying its monolithic CSS. Install Material UI, its default Emotion dependencies, and icons as needed according to the [official installation guide](https://mui.com/material-ui/getting-started/installation/). No Data Grid or paid packages are needed for placeholders. Preserve menu focus/escape behavior and semantic main/navigation regions.
4. **Declarative URL routing.** Use React Router's declarative BrowserRouter with route links/current states, root redirect, and a catch-all not-found view. This supplies history and addressable pages that component-local selection state would not. Keep a typed route manifest containing each path, label, and heading so desktop/mobile navigation and content agree. The [official routing](https://reactrouter.com/start/declarative/routing) and [navigation](https://reactrouter.com/start/declarative/navigating) guides define the supported pattern. Verify direct-link fallback in both Vite dev and preview; a future hosted server will need its own fallback configuration.
5. **Small modules rather than complete pages.** Suggested boundaries are `src/app` (providers/router), `src/components` (layout/navigation/placeholder), and `src/theme`. A shared placeholder component renders each route's heading, short intended purpose, and explicit unavailable-state copy. The shell shows xSyncrAI and a concise scaffold notice, without invented organization/user identity. Leave API clients, global data stores, business tables, auth guards, and backend proxy settings to later stories.
6. **Behavior-focused checks.** Use a compatible Vitest and React Testing Library setup to test route selection/current link, root redirect, placeholders, unknown routes, and menu interactions. Avoid snapshot-only tests or asserting internal MUI class names. Verify browser history, direct link/refresh, keyboard focus/Escape, desktop layout, and 390px navigation in a real browser against dev and preview builds; record the observations. Typecheck/lint/tests/build establish the foundation, not business readiness.
7. **Track evidence without duplicate checklists.** The OpenSpec checklist owns implementation steps. `tasks/xSyncrAI-002.md` records decisions, changed-file summaries, verification, and artifact links. Keep task/index/backlog status aligned by exact story ID; do not overwrite xSyncrAI-001 or other stories. Existing archived changes and pending archive-related edits remain untouched.

## Risks / Trade-offs

- Scope can balloon into reproducing the interactive HTML mock -> implement only shared chrome and route placeholders; retain the separate mock.
- Package/runtime incompatibility -> choose supported compatible versions, declare Node requirements, lock dependencies, and validate clean installation before coding the shell.
- BrowserRouter needs fallback support -> verify dev/preview and document that hosted routing is later work.
- Navigation may appear functional while business features do not exist -> provide clear placeholder copy without fabricated counters or enabled business actions.
- Mobile drawer focus and overflow regressions -> retain MUI's supported dialog behavior and verify keyboard use and a narrow viewport explicitly.

## Migration Plan

Add the independent frontend package without changing backend code or the HTML mock. Install locked dependencies, run focused checks, build, and validate dev/preview navigation before updating acceptance status. No stored user data or released API contracts are migrated. Rollback removes/reverts this change's frontend and tracking edits; no existing local environment or archived specification should be deleted.
