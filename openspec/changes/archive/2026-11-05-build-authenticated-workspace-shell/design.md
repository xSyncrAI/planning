# Design

## Context

See [proposal](proposal.md) for motivation. The current React app has six anonymous placeholder routes, one reusable ConnectivityPanel, Material UI theme/layout and React Router routing. Existing tests assume public navigation and must be revised deliberately. There is no session API client, provider, Redux dependency or domain store. [002's discrepancy note](../../../../tasks/xSyncrAI-002.md#acceptance-discrepancy-found-during-documentation-consolidation) records an undelivered Redux-slices request in its current backlog acceptance; 051 will provide that state foundation without altering 002's historical status/evidence.

Delivered APIs in consumer release 2.2.0 supply GET auth/me with user/expiry/active memberships, GET auth/csrf with owner or pre-login proof, and POST auth/logout. Cookies are HttpOnly, owner expiry is fixed at eight hours, and every server request checks revocation/version/account state. GET bootstrap requires trusted Origin or trusted Referer; mutations require exact Origin plus proof. See [session guide](../../../../backend/SESSIONS.md). The existing same-origin Vite development/preview proxy supports these paths. No backend contract or migration change is needed.

The [mock](../../../../mocks/index.html) and [walkthrough](../../../../mocks/README.md#owner-login-and-account-preview) establish navy sidebar, organization context/header, account footer/avatar, terracotta actions, desktop/narrow navigation, sign-out, session-ended and no-membership experiences. Its fixed identity/business data, sample sign-in, reset-data/expiry buttons and five-character password minimum are simulation mechanics. The login/recovery forms belong to 052 and are not copied into 051.

## Goals / Non-Goals

**Goals:** Deliver a real cookie-session shell that 052 can enter, expose current account/membership state safely, make async transitions predictable, align the shell appearance with the mock, and preserve the existing diagnostic without a database dependency.

**Non-Goals:** Account credential/registration/verification/recovery forms (052), business-page implementations, server-wide organization/role authorization (013), browser-persisted login, new authentication protocols, analytics/real metrics, or copying mock fixtures into product state. Client route guards are presentation boundaries, not server authorization.

## Decisions

### 1. Explicit private and public route groups

Keep the six existing workspace URLs. Root targets Overview through the guard; a current-account 401 sends visitors to `/login`. Private destinations mount neither WorkspaceLayout nor page content until the server confirms an enabled/verified identity and at least one active membership. Pending checks show a focused accessible loading state; service/validation failures show an account-service-unavailable view with explicit Retry and a diagnostics link. Empty memberships show no-workspace access with Sign out, without owner navigation. Unknown URLs use an honest public not-found view with a guarded Overview link; no owner identity is exposed by a catch-all.

Add public `/diagnostics` outside the owner shell. Reuse ConnectivityPanel unchanged in behavior there and on authenticated Overview. Do not trigger auth/me or CSRF on the public diagnostics route; do not turn the demo API into an authenticated business API. Update README/dev-launcher hints and relevant verification navigation references so the credential-free three-service setup remains usable. Existing backend health/demo and HTTP snapshots remain unchanged.

Until 052, `/login` is a branded truthful account handoff with a Sign in heading, an explanation that account pages are pending and a public diagnostics link. It has no credential inputs, sample sign-in button or fabricated authority. Live session acceptance uses a real API-created synthetic session through the test harness; no runtime test-login endpoint or cookie-editor UI is added. 052 replaces only the handoff content and reuses the session-entry operation. Retain a return target in memory/router state only when it exactly matches one of the six workspace paths; discard query/fragment/unknown/external targets and fall back to Overview.

Alternative: leave anonymous workspace navigation enabled or add a temporary credential form. The first defeats the story's authenticated boundary; the second duplicates 052 and hides its unfinished scope.

### 2. Redux state, with secrets outside actions and stores

Add compatible Redux Toolkit and React Redux dependencies using the existing Node 24/npm lockfile workflow during apply; no dependency installation in planning. Use a configured application store and typed hooks. Session slice holds only serializable status, validated profile/memberships/expires_at, safe error/correlation metadata and request generation. Workspace slice holds selected organization id and navigation-related state. A fresh store is injectable per test. Add a documented entry operation for 052 to call after login, which discards old context and refetches me; do not trust login response alone as membership authority.

Keep CSRF proof in a module/service closure with only a session-generation reference; never in Redux, Redux actions/DevTools history, URL, browser storage or logs. HttpOnly owner cookies remain browser-managed. No Redux persistence middleware. Disable state-inspection integration outside development, and never dispatch credentials or whole secret-bearing HTTP responses. Component-local drawer/open state stays local; business records and auth forms are not represented by invented slices.

Use abortable operations and generation/request-id checks to reject results from an older session or organization. Reset session/workspace state and abort private work on identity change, confirmed sign-out, 401 or expiry. A post-login refresh or changed identity/expiry also advances the session generation, including when the same user signs in again. React StrictMode remounts must not strand the app in loading or let an aborted first request overwrite a fresh request. Organization change clears prior organization state before accepting future results. A cross-tab BroadcastChannel carries only invalidation events, with no identity/proof payload; notifications cause a fresh server check and can never authenticate a tab. Focus/visibility revalidation provides a fallback when the channel is unavailable.

### 3. Validated, bounded same-origin session transport

Add a small session client alongside the existing diagnostic client. Use relative application API paths, explicit same-origin credentials, no-store and request correlation. Bound requests to ten seconds with AbortController; an AbortError caused by supersession is not rendered as a service outage. Validate me response structure against current consumer components: canonical UUID ids, valid timestamp, allowed role enum and well-formed memberships. Structurally invalid 200 is a safe error, never an empty-access or authenticated result. Do not display raw server error bodies or submitted values.

On initial startup, protected navigation and foreground resume, fetch me before exposing protected content; deduplicate concurrent checks and hide private views while current validation is uncertain. 401 distinguishes initial signed-out from a previously authenticated session ending. 403 and dependency/transport errors do not masquerade as successful logout; use safe access/service errors with retry as appropriate. Do not retry state-changing calls automatically. Diagnostic requests retain their separate existing behavior and client validation.

For ordinary shell pages, fetch auth/csrf through the same-origin proxy with the existing trusted Referer bootstrap behavior; never attempt to set a forbidden browser Origin header. Unsafe fetch supplies X-CSRF-Token, while the browser supplies Origin. Preview acceptance must configure the exact loopback preview origin in backend settings rather than add a wildcard. Token landing pages are 052: their no-referrer policy means that workflow must explicitly reconcile safe bootstrap with the current Origin/Referer contract; 051 does not silently weaken the backend's bootstrap policy or claim that token-page behavior is solved.

### 4. Membership selection and fixed expiry

Initial selection uses the first membership in the API's canonical organization-id ordering; do not hard-code Acme or infer an organization from a URL. One membership displays its organization directly; multiple memberships offer a labelled selector of only returned active memberships. Display current membership role and user initials derived from real display name, with a readable fallback that invents no identity. Escape/render profile values as text. Long names wrap/truncate accessibly without overflowing the header/footer.

Keep selection only in memory. Preserve it across a valid same-session recheck if still active. If the selected membership disappears, clear private/organization state, require explicit selection from remaining memberships, or show the no-access state if none remain; never silently substitute another organization's records. All six destinations remain navigation placeholders regardless of role; no unsupported business actions are enabled. Future API operations must independently enforce role/membership in 013 and their owning stories.

Schedule UI expiry from the returned expires_at, using server Date when available to reduce client clock skew and a bounded fallback when absent. The server remains authority; no timer extends expiry. Revalidate on foreground resume so sleeping/background tabs cannot display old content. At the fixed boundary remove private state and reach `/login` with session-ended feedback; no automatic renewal or remember-me. Tests use controlled clocks; runtime exposes no simulate-expiry control.

### 5. Shared sign-out and 052 handoff

Include the mock's Sign out action in the shell and empty-access state. Obtain a matching current-owner proof immediately before POST logout; keep proof in closure and discard it whenever the session generation changes. Disable duplicate submission and prevent late me responses from restoring context. Success or 401 clears local private state and reaches the account handoff. A 403 invalidates the cached proof, offers fresh proof acquisition and an explicit retry; it never automatically replays POST. A 503/network failure reports that sign-out could not be confirmed and keeps the session in a guarded retry/error state rather than claiming revocation or reading/deleting HttpOnly cookies.

After confirmed logout broadcast invalidation and remove private caches, including organization selection. A tab seeing another tab's logout/identity-change signal must revalidate before showing workspace content. 052 owns credential forms/landing pages and user-facing recovery interactions; it consumes session refresh/invalidation/return-target helpers instead of adding another auth store or logout implementation. Its five-character mock minimum does not modify real API password policy here.

### 6. Scoped appearance and content states

Translate the mock's shell into the existing Material UI layout/theme: navy sidebar, compact brand mark, organization context block, six named navigation links/current indication, real account footer, white context header, warm background and restrained terracotta emphasis. Target the mock's 224px sidebar, 76px desktop header and desktop spacing; align the narrow-screen drawer transition with the mock's 800px breakpoint. Use accessible contrast/focus tokens rather than reproducing an inaccessible color combination. No new raster asset is needed.

Retain existing skip-to-content, heading focus, keyboard menu open/Escape/focus restore and route announcements. Loading/error/empty states use the same visual system with appropriate status/alert semantics and explicit actions. Replace the bare scaffold chrome with real current-context presentation; keep business content honest with no sample cards, metrics, uploads or simulated outcomes. Label development diagnostics separately from product functionality; remove mock preview/reset controls and fixed sample identity from runtime. Verify desktop and 390px layouts against the scoped mock, including long names and no-access/service states. Do not claim unimplemented 053–059 content matches the mock's business behavior.

## Risks / Trade-offs

- Protected routing removes old anonymous navigation → keep public diagnostics and update the two maintained spec deltas plus setup/check expectations explicitly.
- 051 precedes the login forms it needs for ordinary users → ship a truthful handoff and verify with real API-issued test sessions; 052 completes the browser entry, with no temporary bypass.
- Redux adds dependencies to a small frontend → limit it to session/selection state, keep drawer state local, and document how it addresses the already recorded 002 direction without rewriting history.
- Proof rotation in another tab or cookie replacement races → memory-only proof, explicit retry on 403, request generations and foreground/cross-tab revalidation; server checks remain authoritative.
- Expiry/clock/network uncertainty → fixed-expiry guard plus fresh server validation; unavailable identity never reveals cached private content or becomes fabricated sign-out success.
- Existing token-page no-referrer/bootstrap requirements interact → preserve the current safe shell client contract; require 052 to resolve that page-specific integration before claiming token flow completion.

## Migration Plan

No database or HTTP release migration. During apply, install/lock compatible state dependencies, introduce session/store boundaries, update guarded/public routing and align the shell. Update current setup/diagnostic route references and note that prior anonymous-scaffold assertions now require authenticated fixtures. Keep historical records/releases intact.

Run focused state/client/component tests, frontend `npm run check` and build, and aggregate consumer checks. Cover pending/unavailable/invalid me, initial/later 401, no memberships, multi-membership revocation, race/abort/StrictMode behavior, logout success/403/503, expiry/foreground/cross-tab invalidation and public diagnostics without auth requests. Prove secrets do not enter stores/history/logging. Browser checks at desktop and 390px must verify keyboard flow, direct refresh/back/forward, no private-content flash and safe errors, with a real cookie session established through existing account APIs on an isolated target. Verify real sign-out/expiry using the delivered backend and preserve a credential-free diagnostic success/failure through `/diagnostics`. 052's actual credential pages remain pending.

If reverting the frontend, revoke test sessions and restore the previous frontend/lockfile; no database rollback or session policy weakening is needed. Do not deploy an anonymous fallback around protected business routes as an error recovery strategy.

## Open Questions

No blocking scope decisions remain for review. 052 must design its actual forms and token-page bootstrap/no-referrer integration; those do not change the scoped 051 shell contract. Exact package versions and test-helper names are resolved against the existing runtime/lockfile during apply.
