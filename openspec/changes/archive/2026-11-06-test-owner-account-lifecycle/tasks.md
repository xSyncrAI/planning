# Tasks

## 1. Isolated acceptance environment

- [x] 1.1 Add pinned Playwright/Chromium configuration and a separate frontend acceptance command; verify runner discovery and frontend type/lint checks without changing the fast Vitest command.
- [x] 1.2 Implement the owned PostgreSQL/Mailpit/API/preview launcher with explicit migration, restricted capability files, bounded readiness and cleanup; verify success, startup failure and interruption remove only owned resources and document prerequisites/execution alongside the launcher.
- [x] 1.3 Add an acceptance-only app factory with shared OwnerRouter scoped probes and synthetic metadata fixtures; verify same-org positive reads/writes and probe absence from normal production OpenAPI, documenting foundation-only coverage.

## 2. Complete account journey

- [x] 2.1 Add bounded recipient-specific Mailpit polling and two independent browser contexts; verify both owners register, explicitly request mail, confirm actual links and log into their distinct organizations, with unverified denial and no session issued by confirmation.
- [x] 2.2 Exercise fragment removal, no mutation on landing, explicit confirmation, reload recovery and token replay/wrong-purpose failures; verify real HTTP responses and database state, with no token persistence in browser storage or reports.
- [x] 2.3 Exercise recovery through actual mail and UI for A with two existing sessions; verify reset revokes both, old credentials fail, new credentials work and B remains authenticated; document scenario coverage and neutral request feedback.
- [x] 2.4 Exercise logout and deterministic harness-owned session expiry; verify cookie replay/expired-cookie rejection through me and protected probes, UI private-state clearing, independent-session survival after logout and unaffected B context.

## 3. Isolation, rejection and review evidence

- [x] 3.1 Add bidirectional foreign-organization and foreign-object probes; verify 403 selection denial, indistinguishable missing/foreign 404, no mutation or side effects and working authorized controls using lifecycle-created owners.
- [x] 3.2 Add real HTTP account/probe CSRF matrices for absent/untrusted Origin, absent/mismatched/cross-session proof and consumed pre-login proof; verify rejection before account/token/session/business state changes and document the covered routes.
- [x] 3.3 Add sanitized outcome reporting and leak checks with traces/video/HAR disabled; verify failure output excludes generated passwords, cookies, proofs and email-link tokens, and nonzero failures remain diagnosable.
- [x] 3.4 Review real account pages at desktop and 390px against mock account flows, keyboard/error/focus interactions and overflow; retain only safe screenshots and record results/limitations in the task record, including the maintained 15-character password minimum.

## 4. Integrated verification

- [x] 4.1 Run the documented acceptance launcher twice and verify all design-matrix scenarios pass and owned resources are removed; record scenario totals and tool/runtime versions without secrets.
- [x] 4.2 Run backend and frontend maintained checks, the database verifier and aggregate contract check; verify no wire/production-route drift, then validate OpenSpec, backlog consistency and scoped links/diff and update 015 task/index/backlog status based on actual evidence while preserving 013 status.

## Workflow follow-up

- Present implementation evidence for review; archive only on a separate user request. Future business endpoints retain their own authorization acceptance obligations.
