# Proposal

## Why

[xSyncrAI-052](../../../../tasks/xSyncrAI-052.md) completes the first usable owner-account flow: the APIs and authenticated shell are delivered, but ordinary users still cannot register, verify, sign in or recover an account through the application. Connect the [account mock](../../../../mocks/README.md#owner-login-and-account-preview) to real local services while preserving the [account policy](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md).

## What Changes

- Replace the 051 `/login` handoff with accessible, responsive sign-in; add registration, verification request/confirmation and recovery request/reset pages following the mock's account layout, typography, illustration, feedback and keyboard interactions.
- Connect to delivered registration, verification, login and recovery APIs; reuse 051's session refresh, safe return targets, organization/no-access views, expiry and shared sign-out. No sample authority or browser-stored credentials.
- Capture verification/reset fragment tokens only in memory, remove fragments promptly, require explicit protected confirmation, and provide missing/invalid/expired/replaced/replayed-link, rate-limit and dependency states. Verification and reset never automatically sign in.
- Include the user-approved additive POST `/api/v1/auth/csrf` bootstrap so no-referrer pages obtain proof through exact browser Origin validation. Preserve GET bootstrap behavior, cookie/proof lifetime and account-mutation protection; publish the compatible HTTP candidate and update consumers during apply.
- Use real 15–128-character password policy, preserving spaces and Unicode. The mock's five-character minimum, sample mail links, scenario controls and fixed account are preview mechanics, not runtime requirements.

## Capabilities

### New Capabilities

- `owner-account-onboarding`: Browser account creation, verification, sign-in, recovery, accessible form states and private token handling.

### Modified Capabilities

- `owner-account-policy`: Exact-Origin POST proof bootstrap for no-referrer pages, with existing GET and mutation guarantees preserved.
- `workspace-navigation`: Real account entry and authoritative post-login handoff replacing the temporary 051 experience.

## Impact

Frontend routes, account components, session/client integration, first-party assets and initial document/referrer/cache handling; backend CSRF route and security tests; HTTP candidate/consumer tooling; current account/setup documentation and disposable browser verification. All five dependencies (010, 011, 012, 014, 051) are Done. No database migration, password-policy weakening, external identity/email provider, team administration, client upload login, business-page implementation or 013/015 completion is included. Planning only; implementation evidence remains pending.
