# Design

## Context

See [proposal](proposal.md) for motivation and [onboarding requirements](specs/owner-account-onboarding/spec.md) for observable behavior. Dependencies 010, 011, 012, 014 and 051 are Done. Registration/verification/session/recovery are delivered under HTTP consumer 2.2.0; [service guides](../../../../backend/REGISTRATION.md), [verification](../../../../backend/VERIFICATION.md), [sessions](../../../../backend/SESSIONS.md) and [recovery](../../../../backend/RECOVERY.md) own their exact contracts. Registration creates pending identity/organization/membership but sends no mail. Verification needs pre-login proof and never logs in. Recovery accepts matching pre-login or current-owner proof and revokes all prior sessions on success.

The React app has six guarded destinations, public diagnostics, a temporary sign-in handoff, Redux session/workspace slices and a closure-only session client. `createSessionRuntime` exposes check/logout/refreshAfterLogin, but no account-form client or reset-invalidation entry. Its current logout bootstrap uses GET, which relies on trusted Referer when browser Origin is absent. The initial Vite document currently sets neither no-referrer nor token scrubbing. API errors provide safe codes, correlation and optional field codes; they cannot reliably distinguish all unusable-link causes or confirm SMTP delivery.

The [current mock](../../../../mocks/index.html) and [walkthrough](../../../../mocks/README.md#owner-login-and-account-preview) include login, register, verification request/confirmation, forgot/check-inbox/reset, no-access, expiry and logout. Older task/guide statements that the mock lacks these screens are stale historical context. User-approved planning decision: include additive POST CSRF bootstrap to resolve no-referrer integration. Five-character passwords remain mock-only.

## Goals / Non-Goals

**Goals:** Join real account endpoints to accessible account pages and the delivered shell; resolve token-page privacy/proof acquisition without weakening existing mutations; make API/client/browser evidence reproducible on isolated synthetic accounts.

**Non-Goals:** New auth store, browser persistence, five-character real passwords, additional-organization/team administration, third-party auth/mail/analytics, business dashboards, client upload login, new database schema, hosted TLS infrastructure or completion of 013/015. A complete 052 demonstrates this initial account slice, not complete application authorization or MVP acceptance.

## Decisions

### 1. Routes and account layout

Add `/register`, `/verify-email/request`, `/verify-email`, `/forgot-password`, `/reset-password`; replace `/login` handoff content. Keep `/diagnostics` public and free of auth calls. Use an account layout separate from private WorkspaceLayout, sharing theme primitives: navy left evidence narrative/first-party HTML or SVG illustration, warm neutral form panel, restrained terracotta actions, clear headings and compact brand header below 800px. Do not copy the prototype badge, sample credentials, mail shortcuts, scenario selectors or runtime expiry controls. Use truthful product copy; illustrations do not imply actual reconciliation occurred.

Login links to registration/recovery; registration proceeds to verification-request guidance on neutral 202. Initial verification send is explicit, not an automatic consequence of navigation. Request/resend accepts editable email when registration/login memory is unavailable. Generic recovery acceptance offers another-email/back-to-sign-in actions. Verification confirmation follows the mock's explicit Verify email action. Reset uses two password fields, exact matching, and fresh sign-in after success. Organization creation is only the existing atomic registration operation.

Form state stays component-local. Password visibility toggles preserve focus/value and expose aria-pressed and names. Labels/autocomplete distinguish username/current-password/new-password/name/organization/email; support paste, Enter and login Caps Lock feedback. Length checks count Unicode code points, never UTF-16 units or trimmed/normalized passwords. Do not impose HTML maxLength that truncates valid astral input. Names/email follow safe basic validation and API bounds; the server remains authority for full syntax and compromised-password rejection. Focus first invalid input or safe error summary; use aria-busy/status/alert without announcing a per-second countdown continuously. Contrast, long names, zoom and no-overflow checks apply to desktop and 390px layouts.

Alternative: introduce a temporary simple login form or embed the HTML prototype. Both duplicate or misrepresent the intended real account journey.

### 2. Approved POST bootstrap and privacy headers

Add POST `/api/v1/auth/csrf` in `backend/src/apis/accounts.py`, reusing existing proof issuance rather than adding session authority or persistence. It takes an empty body, returns 200 `{csrf_token}` with no-store, and uses browser-managed cookies. Validate one exact trusted Origin and transport before opening account storage or changing any proof/cookie. No Referer fallback on POST; missing/null/duplicate/untrusted Origin fails 403. Reject a nonempty body with safe 422 before issuance. Preserve existing GET behavior, all cookie selection/ambiguity rules, 15-minute pre-login context, latest-owner-proof rotation and fixed owner expiry. Failure remains safe 503/500 with correlation, no new authority.

Prior proof is intentionally unnecessary only for proof issuance. This does not register, verify, send mail, reset, log in or log out; each later account mutation still needs matching proof, exact Origin and its credential/token input. Document this narrow bootstrap exception in account policy and test cross-origin rejection without state changes. No permissive CORS, forwarded-Origin trust, manual forbidden browser Origin header or token-return bypass is added.

Apply no-referrer early in the initial HTML before assets, and set Referrer-Policy: no-referrer plus Cache-Control: no-store for account HTML in both Vite dev and preview; using the same conservative document policy for the whole SPA avoids route-transition gaps. All account assets are first-party; use no remote fonts, images or scripts. Update the shared session client's bootstrap to POST as well, since global no-referrer also affects shell logout's old GET fallback. GET remains available to older clients. Document equivalent headers for any future hosted SPA server; this story verifies local dev/preview only. Tokens never need a referrer-policy override.

Alternatives considered: relax backend GET trust, override no-referrer for a fetch, or add a same-origin iframe bootstrap broker. The first two undermine the established boundary; the frame adds messaging/lifecycle complexity. The user explicitly chose the additive POST operation.

### 3. Contract publication and deployment ordering

Additive operation targets candidate 2.3.0 when apply starts from CURRENT 2.2.0; rebase onto the next compatible unoccupied minor if another candidate lands first. Use the existing publisher/exporter/compatibility/consumer process in the [HTTP contract guide](../../../../docs/architecture/xSyncrAI-HTTP-Contracts.md); no hand-edited released snapshots or schema-name/version shortcut. The new POST has the existing proof/error schema and no request body. Preserve previous application routes, workflow and business-foundation behavior. Check backend, workflow and frontend consumers and existing stale/incomplete consumer regressions. Publication of a candidate does not automatically approve unrelated inherited functionality.

Deploy backend bootstrap and its consumer artifact before the new no-referrer frontend. An old backend with the new frontend must show unavailable/retry feedback rather than insecure fallback. Roll back the frontend/document policy together if necessary; retain the backward-compatible POST and immutable candidate. No migration, data reset, account deletion or old-session resurrection is needed.

### 4. Shared account client, bounded operations and error mapping

Extend/refactor `frontend/src/api/session.ts` into a shared closure-owned transport used by forms and existing logout. Requests use relative `/api/v1/auth/...`, same-origin credentials, no-store, correlation UUIDs, validated result shapes, JSON bodies for account mutations and a ten-second abort deadline covering body consumption. POST bootstrap itself has no body. Proofs stay in closure with generation/context binding; never dispatch whole login responses, passwords or tokens to Redux or DevTools. Login consumes pre-login context; discard/replace its proof and use authoritative me before account entry. Password/token fields are cleared on success and leaving their flow; never echo raw server text.

Map only allowlisted safe error/field codes. Login 401 is generic; 403 email_verification_required offers the email-send flow without creating authority. 403 forbidden discards proof, clears password where appropriate and offers explicit refresh/retry; never automatically replay POST. 422 shows safe field/form guidance, including server password rejection. Login/reset-confirm 429 parses bounded Retry-After 1–900 and a controlled-clock countdown; malformed/missing values give conservative retry copy. Send 202 always means neutral request acceptance, even if unknown, suppressed or SMTP failed. Begin advisory 60-second resend cooldown after acceptance; reloading cannot erase server quotas. Clear previous success on resubmission. Timeout/abort does not prove server rollback: provide uncertain-result guidance and explicit recovery rather than fabricated failure/success or automatic retry.

Each form has an operation generation and AbortController. Disable duplicates and conflicting local actions while pending, abort obsolete requests on route/token changes, and ignore late results. An abort cannot undo an already committed login/reset; any later private entry still rechecks me. New client errors need safe status/code/correlation/Retry-After fields, preserving existing shell error behavior and proof confidentiality.

### 5. Token capture and lifecycle before account rendering

Use a small first-party startup boundary before mounting React to parse only the allowlisted token routes and a single canonical `token` fragment (43 URL-safe characters), synchronously replace the current history entry with the clean path, and retain the token in a module/service closure. Start the React/router tree only after scrubbing; no token is passed through router state, Redux, storage, DOM attributes or form hidden fields. A thin loader/dynamic render entry makes ordering explicit rather than relying on useEffect after paint. Strip unsupported token-bearing URL material and show a generic missing/invalid-link state; do not accept query-string tokens or generate such URLs.

The capsule is keyed by route/purpose and generation. Rendering/StrictMode remount does not consume or discard it; explicit confirmation reads it without dispatching it. Route exit, success, unusable-token result or replacement clears it. On a new same-route fragment/hash/popstate event, scrub immediately, abort old work and replace the capsule; prevent an older completion from clearing the newer token. Re-entering a scrubbed URL or refreshing cannot reconstruct secrets, so tell the user to reopen the email or request another link. Browser bfcache/pagehide handling must clear sensitive form/token state and revalidate context on resume; private context must not reappear from a restored page.

No mail-send or confirm/reset happens on landing, rendering, bootstrap, StrictMode repetition or link preview. Confirmation is an explicit button/form POST only. Valid proof confers no token authority by itself. Invalid, expired, replaced, consumed and wrong-purpose tokens share the API's unusable-link feedback; do not invent which cause occurred. Policy rejection or retryable dependency/CSRF error can keep the current token only while that flow remains mounted, allowing an explicit corrected retry.

### 6. Session and signed-in account handling

Reuse 051's runtime, typed Redux slices, safeReturnTarget and shared logout. Preserve an exact allowlisted return path in memory/router state across ordinary account navigation; discard query/fragment/external/unknown targets. An email link in a new tab defaults to Overview; no cross-tab token/redirect persistence. After valid login call refreshAfterLogin and inspect the resulting authoritative session state rather than treating its resolved promise as success (current runtime.check handles errors internally). Only ready membership context may navigate to the safe target; empty/revoked membership uses 051's no-access/explicit-selection views. No second auth store or profile fixtures.

Check real current context before offering registration/login while a live owner cookie exists. Show Continue to workspace and explicit shared Sign out to switch account, rather than submitting pre-login operations with owner proof or silently provisioning a second organization. Uncertain account checks offer retry, not assumed signed-out authority. Verification request/confirmation needs pre-login proof: when an owner is active, offer explicit shared sign-out first while retaining a pending confirmation token only in its closure. Logout failure stays guarded, does not submit verification and offers the shared explicit retry. Recovery may use either valid context and is not blocked just because another owner is signed in.

Add a small reset-success invalidation entry to the existing runtime: abort old checks, clear session/workspace/proof state and broadcast invalidation-only notifications after confirmed reset. Do not POST logout after the reset already revoked all sessions. Other tabs must revalidate rather than accept a message as authority. Verification/reset success never calls login/refreshAfterLogin automatically; both return fresh sign-in guidance. Existing fixed expiry/no-access/logout semantics and public diagnostics remain intact.

## Risks / Trade-offs

- Token-page no-referrer suppresses GET bootstrap → approved exact-Origin POST, first-document headers and migration of shared logout bootstrap; prove actual dev/preview requests have Origin and no Referer.
- Initial HTML/privacy ordering and React remounts → startup capsule and early policy, tests for StrictMode/hash changes/history/refresh/bfcache and browser network/log checks.
- Global user/session and pre-login verification contexts differ → explicit switch-account/sign-out flow, matching proof tests, no automatic owner logout or session-authority fabrication.
- SMTP acceptance and send suppression look identical → neutral copy, advisory cooldown only and actual Mailpit acceptance evidence.
- Shared proxy IP limits can interfere with integration runs → isolated projects and fresh synthetic accounts; privileged test fixtures only on disposable targets, never runtime rate-limit/expiry bypass controls.
- Async completion can occur after cancellation → abort/generation checks for display plus authoritative me before private access; never claim cancellation reverses server effects.
- Extra POST is a reviewed API change → compatibility candidate/consumer checks, preserved GET behavior, backend-first deployment and no historical snapshot edits.

## Migration Plan

Implement/tests for bootstrap and candidate first; then shared client/runtime hooks, early document/token boundary and account pages; finish combined browser acceptance with real Mailpit on dev and built preview. Update current service/setup guides that say 051/052 are pending or the mock lacks account screens, keeping historical evidence intact. Do not alter other backlog story acceptance or declare 013/015 Done.

Required checks: frontend check/build, backend check, aggregate HTTP consumers/export compatibility, focused protected bootstrap tests and the relevant disposable real-API harness. Record desktop/390px screenshots and keyboard/autofill/visibility/paste/focus checks against the mock, full registration → explicit verification send → Mailpit → explicit confirmation → login → current account → logout → recovery → reset → fresh login, expiry/no-access/dependency/throttle states, token scrubbing/no-referrer/no-store/no third-party requests and secret-free logs. Preserve the combined account review deferred from 011 until 012/052. Real reset acceptance includes a second preexisting session becoming invalid; it does not claim full cross-organization route authorization.

No blocking product decisions remain. Exact component names and final candidate version are mechanical apply-time choices under this design.
