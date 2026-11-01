# Design

## Context

See [proposal](proposal.md) for motivation and [delta requirements](specs/owner-account-policy/spec.md) for acceptance. Stories 006 and 009 are Done. Backend `src/database.py` already supplies explicit synchronous transactions with fixed capability roles and hidden SQL parameters. The factory currently mounts health/demo only; it has no account database settings. `app_0002` enforces forced RLS and grants `xs_auth` selected helper execution, but no registration write path. `bootstrap_org` requires an already verified identity. `users`, `user_credentials`, `organizations` and `memberships` already provide the necessary account columns and uniqueness constraints.

The adopted [account policy](../../../../docs/architecture/xSyncrAI-Accounts-and-Intake.md#owner-accounts) owns normalization, passwords and transport. Local Compose prepares separate capability files, but the API currently receives no database secrets. The mock's workspace/client flows do not cover owner signup; 009 explicitly assigns that reference gap to 052.

## Goals / Non-Goals

**Goals:** Make the existing identity policy executable with a narrow persistence boundary and protected browser registration; prove concurrency, rollback and restricted-login behavior. Introduce shared pre-login protection without issuing workspace authority.

**Non-Goals:** Verification/token email, login/logout/current-account routes, authenticated CSRF rotation, password recovery, general owner authorization and UI. Existing unverified membership must remain unusable through `member_access`; downstream authorization remains mandatory. No migrations on API startup or changes to workflow runtime.

## Decisions

### 1. Registration wire boundary

Add `POST /api/v1/auth/register` with a closed JSON body containing `name`, `organization_name`, `email`, `password`. Trim names, reject empty values and bound them at 4096 characters. Validate email syntax with a pinned validator that accepts synthetic `.test` addresses without DNS/deliverability calls. Preserve trimmed display case and derive the global key by Python lowercase; enforce its database constraint consistently, including Unicode cases. Do not normalize passwords. Reject extra fields and bound request bytes before expensive hashing (64 KiB maximum).

Return 202 `{"status":"registration_received"}` for valid new or duplicate requests. This acknowledges registration only, without claiming email delivery. Never return IDs or set an owner-session cookie. Validate and hash on both paths before the database call so duplicate handling does not deliberately introduce a cheap account-existence timing branch. No promise of perfectly constant network timing is made. A repeated submission never resets a password or changes an existing identity.

Use existing correlation transport and shared `ErrorEnvelope`: 422 `validation_error`, 403 `forbidden`, 503 `dependency_unavailable`, and generic 500 `internal_error` for unexpected failures. Malformed/oversized input uses 422 with a safe code; never serialize Pydantic input values or SQL exceptions. A network timeout after commit can be retried with the same normalized email; no separate idempotency store is needed because duplicates cannot create additional records. Alternatives: 201 with IDs or 409 duplicate disclose existence; a stub-only service would not meet 010 persistence acceptance.

### 2. Narrow database registration operation

Add a new application revision after `app_0002`; never edit existing revisions. A fixed-search-path SECURITY DEFINER function owned by the existing non-login helper role performs the four inserts. Grant only necessary additional helper-owner table privileges/RLS policies and EXECUTE to `xs_auth`; revoke PUBLIC execution. It accepts normalized/display email, bounded names and an already encoded password hash, generates internal UUIDs, sets initial credential versions to 1, and leaves `verified_at` null. It returns no identity information to the public caller.

Use the unique `email_key` constraint with `INSERT ... ON CONFLICT (email_key) DO NOTHING RETURNING id`. If no user is inserted, return without any other writes. Otherwise insert credential, organization and owner membership in the same surrounding transaction. Do not catch unrelated constraint failures as duplicates. Concurrent conflicts wait on PostgreSQL's unique constraint and produce one complete aggregate. Do not call `bootstrap_org` or relax its verified-user requirement. Raw password material never enters SQL.

Use the existing `auth` transaction helper and the actual restricted auth login. No runtime assumes `xs_gate` directly. Extend version-owned catalog expectations and the reviewed DDL/current schema documentation for the intentional forward change, preserving baseline parity checks at their historical revision. Test 0002-to-head upgrades separately from baseline reference verification. Alternative broad INSERT grants would expose more authority than required.

### 3. Password provisioning

Use the adopted `pwdlib[argon2]` / Argon2id direction with locked compatible versions, per-password salts and explicit recorded parameters. Start measurements at 64 MiB memory, three iterations and parallelism four; record actual hardware, median/p95 latency and peak concurrency memory before adopting final settings. Run hashing in bounded worker threads with a finite per-process concurrency limit, outside database transactions and the event loop. Saturation returns a non-sensitive 503 and never creates partial accounts.

Bundle a versioned offline password blocklist as a deployment asset with source, license, retrieval date, checksum, coverage and matching rules recorded in a manifest. Check the full password against it without trimming or normalization; preserve Unicode input exactly. Missing/corrupt data disables registration safely while diagnostic startup remains usable. Never contact a breach API or send candidate passwords off-host. Blocklist licensing/size and exact locked versions are implementation details to record before shipping; a tiny demonstration list is insufficient evidence of the required common/compromised-password protection. Tests use a deterministic fixture in addition to checks of the shipped asset.

### 4. Pre-login synchronizer CSRF context

Provide `GET /api/v1/auth/csrf` with a closed `{"csrf_token":"..."}` response and `Cache-Control: no-store`. Generate independent 32-byte random cookie and proof secrets. Store only their SHA-256 digests with creation/15-minute expiry in a new application-owned `prelogin_csrf_contexts` table, protected by forced RLS and narrowly granted create/validate/cleanup helpers for `xs_auth`. Match cookie digest then compare proof in constant time using database/server expiry. No signed-cookie/session middleware or browser storage replaces server state.

The cookie is host-only, HttpOnly, SameSite=Lax, Path=/, no Domain: `__Host-xs_prelogin` with Secure under HTTPS and `xs_prelogin_local` only under explicit local/test loopback HTTP opt-in. The proof is held in page memory and sent in `X-CSRF-Token`. Registration validates exact Origin, cookie and proof before hashing or account mutation. Reject duplicate/malformed security headers. Bootstrap requests also require an exact configured Origin; for same-origin safe GET clients lacking Origin, accept an exact allowlisted Referer origin, never arbitrary Host alone. No credentialed wildcard CORS; same-origin `/api` proxy is the required local path.

Contexts are reusable until expiry so validation/duplicate retries are safe. Bootstrap replaces the browser context and removes the prior matching row when available. Index expiry and perform bounded expired-row cleanup during bootstrap plus a documented explicit cleanup command; orphan contexts from lost cookies expire server-side. Persisted digests survive process restarts. Authenticated rotation/binding is a 012 integration requirement, not implemented here. Stateless double-submit and process-memory stores were rejected because the adopted policy calls for synchronizer proof and consistent multi-process behavior.

### 5. Configuration and integration

Add optional account database settings using a private auth-only capability file, validated without logging URLs/secrets. Account dependencies connect lazily; unconfigured/unavailable persistence yields 503 on account routes only. Database-free health/demo and contract export remain functional. Mount only this capability file into the Compose API, never its full administrative profile or migration credentials.

Implement exact trusted-browser-origin and public-origin settings now. Default secure settings require HTTPS; insecure cookies require explicit local/test opt-in and every HTTP origin must use localhost or a loopback IP. Reject wildcard, credentials, path/query/fragment origins and hosted-profile exceptions at startup. Keep published local ports loopback-bound; do not trust forwarded headers from arbitrary clients. Document the existing Vite/Compose `/api` proxy paths. Account bootstrap/registration use no-store; no owner authority is granted. Future email links use the configured public origin.

Publish a new additive minor HTTP contract release through the existing export/compatibility tooling; preserve 1.0.0/1.0.1 and all health/demo wire shapes, update consumer manifests/copies as required by that tooling. New account routes must be accurately live in the new snapshot, not left as contract-only components.

## Risks / Trade-offs

- Password hashing consumes memory and CPU -> bound concurrency and input size; benchmark and record limits. Broader registration abuse controls may be needed before hosted use; send/login limits remain with 011/012/014.
- Persistent CSRF contexts can accumulate -> bounded cleanup, expiry index and documented maintenance; no raw cookie/proof persistence.
- Privileged helper bugs could weaken RLS -> fixed search path, explicit grants, no dynamic SQL and real-login denial tests including PUBLIC and other service roles.
- Generic acceptance can confuse users before 011 exists -> document pending-unverified behavior; no message claims or UI are added here.
- Expanded catalog breaks historical parity assumptions -> preserve baseline verification and add explicit forward-upgrade expectations rather than blessing drift.

## Migration Plan

1. Pin/lock dependencies and package the verified blocklist, then add the forward application revision, catalog expectations and restricted-login tests.
2. Run migrations explicitly with application migrator credentials against disposable data first. Demonstrate repeat upgrade, existing-data preservation and rollback on injected migration failure.
3. Wire the private auth capability and transport settings, then deploy the account-enabled API. No SMTP is required for 010 acceptance.
4. Verify real HTTP registration/CSRF through the local proxy and SQL outcomes via the test harness; publish the additive contract release.
5. Roll back application deployment first if necessary. Remove new helpers/CSRF table only through explicit supported disposable downgrade or a reviewed forward fix; retain user/credential/organization/membership records. Never reset the persistent developer database.

## Open Questions

- Record exact locked dependency versions, chosen blocklist artifact/license/checksum and measured hash/concurrency settings during implementation. These must satisfy the decisions above and are required completion evidence.
