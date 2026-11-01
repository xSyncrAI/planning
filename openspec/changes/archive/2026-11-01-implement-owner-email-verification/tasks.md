# Tasks

## 1. Restricted token and throttle persistence

- [x] 1.1 Add the next explicit application migration, restricted issuance/confirmation helpers and durable send admission/cleanup storage; verify fresh install, app_0003 upgrade and disposable downgrade with catalog/grant checks and document migration/cleanup commands.
- [x] 1.2 Implement per-user atomic replacement/consumption using database time; verify expiry, wrong-purpose, disabled/verified account, rollback, replay, concurrent confirm and resend-versus-confirm cases with real PostgreSQL tests.
- [x] 1.3 Implement email/IP admission and retention; verify cooldown/hour boundaries, unknown-account neutrality, concurrent buckets, shared processes and restart persistence with database tests.
- [x] 1.4 Verify actual restricted auth login can execute only intended helpers, cannot write account tables or access workflow/evaluation/DDL, and unverified membership cannot authorize organization operations; retain database acceptance evidence.

## 2. Verification API and trusted source handling

- [x] 2.1 Add request/confirmation routes and persistence adapters reusing pre-login proof and transport guards; verify documented status/bodies, normalization, bounded inputs, invalid-token distinctions, CSRF/Origin rejection before mutation, no-session success and safe outage responses in backend tests.
- [x] 2.2 Add explicit trusted-proxy source-IP handling and verify socket fallback, spoofed/malformed forwarding headers and actual same-origin proxy behavior; document deployment trust settings and conservative shared-IP fallback.
- [x] 2.3 Publish additive HTTP candidate contracts and live exports without modifying historical releases; verify backend and aggregate contract checks and document the request/confirm API plus unchanged registration orchestration.

## 3. Mailpit delivery and UI handoff contract

- [x] 3.1 Implement bounded SMTP adapter/configuration and commit-before-send orchestration; verify injected SMTP failure/timeout and interrupted-delivery recovery, neutral responses, retained pending accounts and secret-free logs with focused tests.
- [x] 3.2 Configure private Compose Mailpit and fixed public-origin fragment links; verify stored recipient, 24-hour expiry instructions, no automatic login, Host-header independence and no token in response/log/query/audit/workflow output.
- [x] 3.3 Document synthetic local API/email verification steps and delivery retry semantics in the backend guide; cross-check 052 handoff covers /verify-email fragment removal, explicit POST/CSRF confirmation, resend, no-referrer, no browser storage and accessible result states, without adding frontend code.

## 4. Integrated acceptance and delivery evidence

- [x] 4.1 Extend a disposable real PostgreSQL/Mailpit/proxy HTTP harness to register, request, privately extract Mailpit token, confirm, reject replay/replacement/wrong/expired tokens and exercise resend after mail failure; verify no bypass endpoints or token output and automatic harness cleanup.
- [x] 4.2 Run backend make check, database acceptance, localdev checks and aggregate contracts; verify health/demo with no account/mail configuration and database/SMTP outages, plus frontend/workflow regression checks where contracts or shared configuration are affected.
- [x] 4.3 Record acceptance evidence and limitations in task 011, synchronize exact story/task/index status, and run strict OpenSpec validation, backlog renderer check and local-link/diff checks; explicitly retain browser completion in 052 and later client-request/session HTTP enforcement downstream.

## Workflow follow-up

- Request user review before archive; proposal completion is not implementation completion.
