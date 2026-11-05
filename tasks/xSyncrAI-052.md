# xSyncrAI-052 — Build account and organization onboarding pages

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-010, xSyncrAI-011, xSyncrAI-012, xSyncrAI-014, xSyncrAI-051 — all Done |
| OpenSpec change | [build-owner-account-pages](../openspec/changes/archive/2026-11-05-build-owner-account-pages/proposal.md) |

## Retained verification UI scope

User decision on November 1, 2026: [011](xSyncrAI-011.md) delivers API/email only. Preserve the verification browser flow within [052 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-052--build-account-and-organization-onboarding-pages), alongside registration, login/logout and recovery pages.

Implement /verify-email to receive the fragment token, promptly remove it from the URL and keep it only in memory. Bootstrap CSRF and confirm through explicit user action; GET/navigation must not verify. Provide initial verification request after registration, resend with cooldown feedback, accessible loading/success and missing/invalid/expired/replaced/replayed-link and dependency-error states. Set no-referrer, load no third-party resources on token pages and store no token in web storage. Verification does not log the owner in. Consume the archived [011 API contract/design](../openspec/changes/archive/2026-11-01-implement-owner-email-verification/design.md); the mock lacked an owner verification screen when this note was written; its current account preview now includes request and explicit confirmation layouts.

## Proposed change — November 5, 2026

The [proposal](../openspec/changes/archive/2026-11-05-build-owner-account-pages/proposal.md), [design](../openspec/changes/archive/2026-11-05-build-owner-account-pages/design.md), [onboarding spec](../openspec/changes/archive/2026-11-05-build-owner-account-pages/specs/owner-account-onboarding/spec.md), [bootstrap delta](../openspec/changes/archive/2026-11-05-build-owner-account-pages/specs/owner-account-policy/spec.md), [shell delta](../openspec/changes/archive/2026-11-05-build-owner-account-pages/specs/workspace-navigation/spec.md) and [checklist](../openspec/changes/archive/2026-11-05-build-owner-account-pages/tasks.md) define the plan. Follow the [current account mock](../mocks/README.md#owner-login-and-account-preview): real forms and mail/API integration, safe fragment handling, accessible feedback and existing 051 session entry/logout. Organization onboarding is the initial organization created by registration, not team or multi-organization administration.

User approved including POST auth/csrf to support no-referrer verification/reset pages. The plan preserves GET and account-mutation protection, adds exact-Origin bootstrap tests and an additive HTTP candidate/consumer update (2.3.0 if available), migrates shared shell bootstrap and needs no database migration. Real passwords stay 15–128 Unicode characters; five-character mock passwords and mail/sample/scenario shortcuts remain preview-only. No blocking decisions remain; 013/015 and business pages remain separate.

## Implementation verification — November 5, 2026

The account pages, shared client/session integration, early token boundary and approved POST bootstrap are implemented. The combined account journey is verified and the story is In Review. OpenSpec owns detailed progress; no archive/commit/push has run.

Passed frontend `npm run check` (78 tests, TypeScript, lint, consumer regressions) and build; backend `make check` in its activated environment (201 tests, formatting/lint and live contract checks); aggregate `backend/.venv/bin/python scripts/contracts.py check`; focused POST/GET CSRF tests and real isolated HTTP/bootstrap/privacy-header checks. Candidate 2.3.0 was published through the existing tool and all consumers advanced. Historical releases and migrations are unchanged. Build retains a non-blocking approximately 577 kB render-chunk warning.

Real browser evidence uses the disposable `xs052-verify-e010282e3934` environment from [verify_account_pages.py](../scripts/verify_account_pages.py), dev 5191, preview 5192 and Mailpit 57299, with exact trusted origins and API port 57296. Registered two synthetic owners through actual forms, explicitly requested mail, followed real Mailpit verification, tested resend after cooldown, confirmed explicitly and signed into real organizations, then signed out. Preview registration/resend/login were exercised directly; its real token confirmation used the same Mailpit token at the trusted preview origin (the configured mail public origin is dev 5191). No sample-login or token-return endpoint was used for page acceptance.

Verified desktop/390px layout, keyboard Enter/focus, paste/visibility, generic bad credentials with cleared password, real no-membership and fixed-expiry handoffs, API outage/retry, a real server 429 countdown, consumed-link and scrubbed-refresh states, and public diagnostic success/failure clearing previous success. Privileged membership/expiry/throttle fixtures affected only the harness database and were restored/removed afterward. Browser password-save prompts were dismissed; no test credential was intentionally saved.

A separate temporary [network observer/fault fixture](evidence/xSyncrAI-052/audit-proxy.py), outside runtime images, forwarded dev requests and recorded only safe metadata in [network audit](evidence/xSyncrAI-052/network-audit.jsonl). It injected one wrong proof, observed a real 403 without automatic replay, then verified explicit fresh-proof retry. Actual observed POSTs had trusted Origin and no Referer. Initial dev/preview documents carried no-referrer/no-store. Native Chrome storage inspection found zero local/session entries at the preview origin. Network inspection of its fresh load found no remote application resources; the only non-loopback item was the computer-use extension's cursor image. Client/state tests verify passwords/proofs/tokens never enter Redux, router state or storage. Isolated API logs were checked without printing them or secrets. Screenshots: [desktop](evidence/xSyncrAI-052/login-desktop.png), [390px](evidence/xSyncrAI-052/login-mobile.png).

Browser automation used native Chrome controls after extension navigation/DOM methods failed; viewport override was reset. The user completed the credential-change handoff and fresh sign-in on November 5, 2026. Chrome showed the authenticated synthetic owner and correct organization at `/overview`; [fresh-login evidence](evidence/xSyncrAI-052/reset-fresh-login.png) preserves the result. The independent pre-reset session returned 401 after reset, and a fresh login attempt with the original password also returned 401. The new password was neither requested nor captured by the agent. This completes the combined account review deferred from 011; 013/015 and business-page acceptance remain separate.

Final strict change validation, generated backlog consistency, local links/anchors and scoped diff checks passed. The temporary observer and frontend servers were stopped, the in-memory secondary-session process exited, and the disposable harness containers/volumes were removed. Existing user PostgreSQL was preserved. Review this change before requesting sync/archive; no archive, commit or push ran.

## Spec sync — November 5, 2026

Synced `build-owner-account-pages` into maintained [owner account onboarding](../openspec/specs/owner-account-onboarding/spec.md) (eight new requirements), [owner account policy](../openspec/specs/owner-account-policy/spec.md) (browser CSRF clarification and referer-free bootstrap), and [workspace navigation](../openspec/specs/workspace-navigation/spec.md) (real account-page handoff). Existing purposes and scenarios were preserved. Strict validation passed for all 22 maintained specs and the active change; backlog consistency and local-link/diff checks passed. The change remains active and story status remains In Review; sync does not assert additional acceptance or archive the change. Next: finish review, then request archive.

## Archive — November 5, 2026

Archived `build-owner-account-pages` at the user’s request after completed review evidence and all 14 tasks. All three delta specs were already synced and verified against maintained specs. Strict specification validation, archived-change validation, local links, backlog consistency and active inventory checks passed. Story status is Done; evidence and archived artifacts are preserved. No commit or push was performed. Remaining business-page and 013/015 scope is unchanged.
