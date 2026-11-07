# Design

## Context

See [proposal](proposal.md) for motivation. `backend/tests/test_{accounts,verification,sessions,recovery}.py` exercise HTTP contracts largely with mocked stores. `database/verify.py` aggregates restricted-role PostgreSQL checks; `database/verify_authorization.py` already supplies test-only OwnerRouter operations. `frontend/src/account/account.test.tsx` uses mocked fetch, and `frontend/package.json` has Vitest but no browser runner. `database/cluster.py` provides ownership-checked disposable PostgreSQL. The frontend account pages and shared session runtime are delivered by 051/052.

The authoritative contracts are [owner policy](../../../specs/owner-account-policy/spec.md), [account UI](../../../specs/owner-account-onboarding/spec.md), [workspace](../../../specs/workspace-navigation/spec.md) and [tenant boundary](../../../specs/tenant-identity-storage/spec.md). Dependencies 010–012 and 014 are Done; [013](../../../../tasks/xSyncrAI-013.md) is In Review with an archived, implemented foundation. Use that foundation without marking the broader story complete. No delta specifications are needed because the change tests existing contracts.

## Goals / Non-Goals

**Goals:** Repeatable browser/API/database/email evidence for 015, with independent owner sessions and explicit state assertions for rejected operations. Review real account screens against the mock at desktop and 390-pixel widths.

**Non-Goals:** New account behavior, migrations, production test controls/routes, intake or case endpoints, actual file download, real client-session lifecycle, durable workflow authentication, broader story 060 acceptance, or changing 013 status. Secure hosted transport remains covered by existing policy tests; local browser acceptance uses the explicit loopback HTTP profile.

## Decisions

### 1. One owned environment with explicit lifecycle

Add a dedicated Python acceptance launcher alongside existing local development tooling. Reuse DisposableCluster and explicit provisioning/migration functions, create separate auth/app capability files in a private temporary directory, and start dedicated Mailpit, API and built-frontend preview processes on loopback ephemeral ports. Use a unique run identifier for containers, accounts and messages; readiness checks have deadlines. The launcher passes actual origins to API settings and Vite's preview proxy target. Do not reuse demo/developer databases or shared inboxes, accept arbitrary reset targets, or run the full Compose stack merely to test accounts.

Use the existing Mailpit image/version from localdev configuration. Runtime processes receive only restricted capability files. Administrative access stays in the parent harness for provisioning, synthetic resource fixtures and deterministic expiry. Cleanup runs after success, failure, timeout and interruption, stopping only owned processes/containers and removing credentials. A second run must work without stale ports or state.

### 2. Playwright Chromium against actual services

Add Playwright as a frontend development dependency with a separate acceptance command, leaving the fast Vitest command independent. The launcher invokes the repository-pinned runner; document explicit browser installation rather than downloading it implicitly. Use separate browser contexts for A and B, and a second A context to prove all-session reset revocation. Do not mock fetch, SMTP, password hashing or persistence in acceptance paths. Mailpit polling is bounded and filters recipient/run identity; follow links extracted from captured messages, never synthesize secrets from database rows.

API negative tests use real HTTP and isolated cookie jars, bootstrapping matching proof and exact Origin. They may reuse browser-context request clients for valid sessions. Do not transfer cookies across identities except in explicit replay/foreign-proof cases. Obtain fresh pre-login proof after login consumes its context; pre-login-only actions must use a signed-out context or explicit UI sign-out.

### 3. Evidence matrix

| Area | Required integrated evidence |
| --- | --- |
| Two organizations | Register A/B through UI; explicit send; real Mailpit links; unverified login denied; explicit confirmation grants no session; login displays each real organization and identity. |
| Token landing | Fragment scrubbed before rendering; no mutation on landing; explicit confirmation/reset required; reload without token gives recovery guidance; reused and wrong-purpose links fail. |
| Recovery | Request for A returns neutral feedback; actual reset mail; reset requires valid matching password; old password and both pre-reset A sessions fail; fresh A login succeeds; B remains valid. |
| Logout | Valid session proof revokes current session and clears browser context; captured old cookie fails replay; another independently created session remains valid. |
| Expiry | Parent harness ages a selected owned session using valid created_at/expires_at values; real me/probe requests fail with retained cookie; protected UI navigation removes private content; B is unaffected. No eight-hour sleep or runtime expiry bypass. |
| Tenant isolation | A can access an A fixture; A selecting B gets 403; A requesting a B object under A's scope matches missing-object 404; writes make no change. Reverse A/B checks as well. |
| CSRF | Account and probe mutations reject missing/untrusted Origin, missing/mismatched proof and another session's proof; old pre-login proof cannot authorize owner mutation. Snapshot affected account/token/session/business state before/after to prove no mutation. |
| Browser presentation | Desktop and 390px account flow, keyboard submission, field feedback, visible focus and no horizontal overflow; screenshots of safe token-free states and manual comparison to the mock account walkthrough. |

Preserve 15–128 Unicode password policy despite the mock's documented preview-only five-character minimum. Registration's initial verification request remains explicit. Use fresh contexts/accounts to avoid incidental cooldown/proof rotation conflicts; exercise limits in existing focused suites rather than disabling them globally.

### 4. Authorization probes remain harness-only

Build an acceptance-only app factory wrapping the real app and registering OwnerRouter read/write probes before startup. Probe callbacks use real restricted app connections and organization-scoped synthetic metadata, following `backend/AUTHORIZATION.md`; the normal production factory/OpenAPI must remain free of these routes. Prove both valid access and denial, so an always-denying fixture cannot pass. Cross-org denials must precede side-effect spies. This proves the foundation using owners established through actual lifecycle endpoints, not actual business endpoint delivery. Keep probe assembly and fixture seeding outside product routes.

### 5. Reports contain outcomes, not secrets

Emit scenario names, statuses, durations and safe correlation IDs. Do not persist Mailpit message bodies, passwords, cookies, proofs, token URLs or raw HTTP bodies in reports. Disable Playwright tracing/video/HAR and failure screenshots during secret-bearing pages; capture only scrubbed, password-empty states. Redact process diagnostics and scan captured logs/reports against in-memory generated secrets before declaring success. Return nonzero for assertion/readiness/cleanup failure and identify the failed stage without dumping secret values.

## Risks / Trade-offs

- Browser provisioning adds setup cost → keep browser acceptance separate from fast checks and document supported Node 24/Python 3.13/Docker/browser prerequisites.
- Test-only probes could diverge from future routes → use shared guard, assert absence from normal OpenAPI, retain explicit coverage limits and downstream endpoint obligations.
- Time/proof/rate-limit coupling can cause flaky results → targeted expiry, fresh contexts, bounded polling and explicit sequencing; no arbitrary sleeps.
- Container/process failure could leave resources → ownership labels and finally cleanup, failure-path checks and repeat-run verification.
- Automated screenshots cannot establish visual parity → record desktop/narrow keyboard review against `mocks/index.html` account screens and `mocks/README.md`; do not claim pixel-perfect parity from passing functional tests.

## Migration Plan

No schema or public contract migration. Implementation adds test tooling, pinned dependency/lockfile and execution documentation. Rollback removes that tooling/dependency; no persistent developer data is touched. Runtime defects discovered by acceptance must be reported and scoped before changing specified behavior. Planning has no blocking open product questions; runner paths and report naming are routine implementation choices.
