# Tasks

## 1. Session transport and shared state

- [x] 1.1 Add/lock compatible Redux Toolkit and React Redux dependencies, configured store and typed session/workspace slices; verify fresh stores, serializable reset/selection behavior and absence of credentials/proofs in actions/state, and document state ownership without rewriting 002's historical completion claim.
- [x] 1.2 Add the bounded same-origin me/CSRF/logout client against consumer 2.2.0; verify valid/invalid payloads, safe errors, correlation, timeout/abort behavior and closure-only proof handling, documenting exact Origin/Referer/proxy requirements and the 052 token-page handoff.
- [x] 1.3 Implement session checks/generations, fixed-expiry scheduling, foreground/cross-tab invalidation and the post-login refresh entry for 052; verify StrictMode/remount, late-result rejection, initial/later 401, unavailable dependencies and controlled-clock expiry in focused state/lifecycle tests.

## 2. Authenticated navigation and account context

- [x] 2.1 Gate all six workspace routes, add loading/error/empty-access and truthful `/login` handoff, and preserve public `/diagnostics`; verify no private-content flash, public diagnostics making no auth calls, safe allowlisted return targets and direct/back/forward navigation; document the changed public/private route boundary.
- [x] 2.2 Render real current user/organization/role and active-membership selection; verify deterministic initial selection, no-membership state, explicit recovery from membership revocation, identity changes and cleared organization state with no fabricated account/business data.
- [x] 2.3 Add shared sign-out for the shell/empty-access state; verify duplicate prevention, success/401 cleanup, proof-rotation 403 with explicit retry, 503 without false success and cross-tab/late-me safety; document how 052 consumes the shared operation.

## 3. Mock-aligned accessible presentation

- [x] 3.1 Translate scoped mock sidebar/header/account footer/theme into Material UI, retaining skip links, heading focus and drawer keyboard behavior; verify desktop/390px layout, long names, contrast/focus, Escape/focus restore and no horizontal overflow with component checks and visual review evidence.
- [x] 3.2 Present consistent loading/error/empty/unimplemented-content views and keep diagnostic/business claims distinct; verify no sample identity/metrics, runtime preview controls or enabled unimplemented actions, and update README/dev-launcher/current diagnostic entry references while preserving historical evidence and backend HTTP behavior.

## 4. Integration and delivery evidence

- [x] 4.1 Run frontend `npm run check`, build and aggregate HTTP consumer checks; verify lockfile/runtime compatibility, no changes to historical HTTP releases and updated authenticated routing tests alongside existing diagnostic validation/error regressions.
- [x] 4.2 Verify local development and built preview with real API-issued synthetic owner sessions on isolated targets; record browser desktop/390px keyboard/direct-refresh/history, sign-out/expiry, no-access/service-error and scoped mock comparison evidence, plus credential-free `/diagnostics` three-service success/failure, without adding runtime auth bypasses or claiming 052 credential-page completion.
- [x] 4.3 Record checks/limitations in task 051 and align scoped task/index/backlog progress; verify strict OpenSpec validation, generated backlog consistency, links/anchors and scoped diffs, leaving 052 forms and 013 server authorization acceptance pending.

## Workflow follow-up

- Review the authenticated shell and recorded evidence before requesting sync/archive. No automatic implementation of 052, archive, commit or push.
