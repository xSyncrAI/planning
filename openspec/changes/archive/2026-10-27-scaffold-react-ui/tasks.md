# Tasks

## 1. Frontend foundation

- [x] 1.1 Set xSyncrAI-002 to In Progress in its task record, task index, and backlog Markdown/JSON; verify each exact story-ID entry agrees and xSyncrAI-001 remains unchanged.
- [x] 1.2 Create the React TypeScript Vite application in `frontend/`, choose compatible Node/tooling versions, declare the runtime, and commit the npm lockfile as part of the deliverable; verify a clean `npm ci` and initial typecheck/build without the backend running.
- [x] 1.3 Add compatible Material UI/Emotion, React Router, focused testing/lint tooling, and `dev`, `typecheck`, `lint`, `test`, `check`, `build`, and `preview` scripts; document runtime/setup commands, loopback URLs, and scaffold limitations in `frontend/README.md`, then verify the scripts run as documented.

## 2. Themed shell and responsive navigation

- [x] 2.1 Implement shared theme/providers and the xSyncrAI AppBar/Drawer/main layout with persistent desktop and temporary narrow-screen navigation; verify shell/menu tests and document the intended layout and scaffold notice in the frontend README.
- [x] 2.2 Add the typed six-destination route manifest and shared navigation with accessible names, visible keyboard focus, current-page indication, and menu close behavior; verify link/current-state and keyboard/menu interaction tests without relying on MUI internal class names.

## 3. Placeholder routing

- [x] 3.1 Implement the six route placeholders, `/` redirect to `/overview`, and unknown-route view with Overview recovery; verify navigation, headings, redirect, and not-found tests, and document the route list and local-server fallback requirement.
- [x] 3.2 Ensure all placeholders identify unavailable functionality without invented business counts/results/identity or enabled business actions; verify route-level user-visible behavior tests and inspect the rendered pages for misleading claims.

## 4. Integrated verification and task evidence

- [x] 4.1 Run clean locked installation, `npm run check`, and `npm run build` for the completed frontend; record versions, commands, and results in `tasks/xSyncrAI-002.md` and resolve failures before marking complete.
- [x] 4.2 Run dev and build-preview servers without backend/workflow services; verify all routes, direct links/refresh, browser back/forward, root redirect, unknown-route recovery, desktop and 390px layout, keyboard focus/Escape and mobile menu closure in a real browser; record evidence and stop verification servers afterward.
- [x] 4.3 Record changed files, scope decisions, and acceptance evidence in the task record; verify local links, `git diff --check`, OpenSpec strict validation, and status consistency across task/index/backlog Markdown/JSON, marking xSyncrAI-002 Done only when all acceptance checks are satisfied.

## Workflow follow-up

- Review the implementation before separately requesting archival.
- Commit or push only when requested. The HTML prototype and archived xSyncrAI-001 artifacts are unchanged by this task.
