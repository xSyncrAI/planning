# Design

## Context

See [proposal](proposal.md) for motivation and [acceptance delta](specs/demo-connectivity/spec.md) for observable requirements. `localdev.manage.diagnostic` sends HTTP through the frontend proxy but cannot verify React rendering. `scripts/compose-verify.sh` owns disposable infrastructure and tests workflow outages; its migration check prints revisions rather than comparing sets. Existing Playwright lifecycle acceptance uses a separate host API and does not launch the workflow.

Design is warranted because lifecycle control spans Compose, browser execution and independent migration histories. All prerequisites, including 044, are Done. No new business graph integration is required.

## Goals / Non-Goals

**Goals:** deterministic stage reporting, real HTTP and browser evidence, explicit migration authority, isolated fault injection, bounded cleanup, and reusable ownership patterns.

**Non-Goals:** changes to application HTTP contracts, business behavior, database migrations or schema; replacing the broad Compose verifier; account/ingestion acceptance; extending 044; proving full environment readiness from diagnostic success.

## Decisions

### Dedicated command and owned Compose project

Add `./scripts/connectivity-smoke.sh`, delegating orchestration to `localdev/connectivity_smoke.py` using backend Python. Reuse `compose.yaml`, pinned images, private profile preparation and explicit database tooling. Generate a unique project and temporary private folder; sanitize inherited Compose/project/target variables and supply explicit project/file arguments. Publish dynamic loopback ports and discover mappings from Compose. Accept no external project/database target. Preflight Docker/Compose, Python 3.13, supported Node 24, locked frontend dependencies and the pinned Chromium executable before creating resources. Never install prerequisites automatically.

A standalone harness avoids making the existing broad verifier depend on host browser tooling or conflating it with quick developer startup. Extending host-only acceptance would duplicate the Compose networking path and image behavior being verified.

Run frontend, API, workflow and PostgreSQL with a harness-only override disabling automatic validation/normalization; no evidence is submitted. Mailpit/scanner are outside this diagnostic gate and need not start. Ordinary Compose defaults remain unchanged. This prevents scanner signature warmup from determining diagnostic smoke availability; the broad verifier still owns full dependency readiness.

### Browser execution and parent-owned faults

Use a dedicated `frontend/acceptance/connectivity-smoke.mjs` entry through the existing pinned Playwright package, independent of lifecycle.spec.ts discovery and account-specific configuration. Launch actual Chromium against the built Compose frontend. The parent launches bounded browser phases and owns all stop/start operations; browser input is only the generated origin and stage, never administrative credentials. Phases return structured stage outcomes; parent errors remain nonzero. Do not add test control endpoints.

Each success phase fills Demo message, observes the real POST request/response without fulfilling or modifying it, checks UUID correlation and the full diagnostic contract, and asserts visible result fields. Workflow/application outage phases first establish visible success in the same page, signal readiness to the parent, wait for the parent to stop the dependency, then submit and assert error plus cleared success. Restore services and explicitly retry in that page. Use a bounded stdin/stdout handshake with fixed message types; no shell execution from browser-controlled strings. This preserves the stale-success test across the outage instead of using a fresh page that never held success.

Workflow outage additionally asserts correlated 503 `workflow_unavailable` and API liveness. For API outage, accept the frontend proxy's failure transport while requiring the panel error and successful recovery; do not bind acceptance to a Vite-specific status code. No route interception or fake success payloads are permitted.

### Database gates and independent readiness

Add harness helpers that use existing `database.manage.configuration`, Alembic script-directory heads and migration-context current heads. Compare exact sets for app, workflow and evaluation through their separate migrator credentials in the one-shot administrative context. Do not hard-code revision strings or grant runtime DDL access. Reuse restricted database checks from `localdev.manage` with bounded connection/query deadlines.

First bootstrap the disposable database with one history deliberately at a valid predecessor (app at base on the empty target is sufficient), assert migration mismatch with an explicit expected diagnostic, then explicitly upgrade all histories, initialize again, and require matching heads and restricted access. Never falsify version-table contents or downgrade populated data to create the negative case. Distinguish intended mismatch from connection or tooling errors.

Stop only owned PostgreSQL, require a specifically classified readiness connection failure, assert API liveness and successful browser round trip, then restore PostgreSQL and reassert readiness and heads. Database failure must not be reinterpreted as a diagnostic outage.

### Deadlines, cleanup and evidence

Use subprocess argument arrays, process groups, finite build/start/migration/browser deadlines, and short bounded readiness polls. Defaults: build up to 15 minutes, service startup/migrations up to 180 seconds per stage, HTTP calls up to 10 seconds, browser phases up to 90 seconds, and cleanup up to 180 seconds. Terminate and reap timed-out owned child processes. Install interruption handling before the first resource creation; attempt project-scoped removal even after partial startup. A failed cleanup overrides a passing result. Never run global prune or stop unrelated services. Remove owned private temporary files after containers are gone; report retained private paths if cleanup cannot finish.

Output fixed stage names and sanitized actionable errors, plus a small ignored JSON summary under `output/connectivity-smoke/` containing stage outcomes and correlation evidence, without credentials or raw database URLs. Disable trace/video/HAR and automatic screenshots. Keep logs private and redact before surfacing diagnostic excerpts. Expected outage assertions count as passing only when the required failure and subsequent recovery are observed.

## Risks / Trade-offs

- Docker image builds are slower than unit tests → document smoke as explicit acceptance, keep component/service suites fast, reuse image cache.
- Dynamic ports and startup races → discover actual mappings and poll functional readiness with finite deadlines.
- Error-only checks can pass for unrelated faults → assert specific workflow/database error classes and post-restoration success.
- Cleanup interruption can leave resources → record ownership immediately, handle signals, verify removal and report exact owned cleanup context on failure.
- Disabling evidence consumers narrows coverage → label results as connectivity acceptance; retain broader environment and intake verifiers.
- Host Chromium adds prerequisites → use the existing pinned dependency and explicit documented installation; missing browser fails before provisioning.

## Migration Plan

No product schema or contract migration. Add harness, browser entry and documentation; verify current database histories without altering their sources. Rollback removes this command and its documentation only. Existing developer/demo state is never a migration target.

## Open Questions

No blocking scope questions. Actual platform and duration evidence will be recorded during apply; untested architectures must remain identified as unverified.
