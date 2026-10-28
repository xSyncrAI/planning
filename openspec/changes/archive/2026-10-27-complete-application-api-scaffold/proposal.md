# Proposal

## Why

xSyncrAI-001 needs a reproducible, independently runnable application API before later services and business features are connected. A FastAPI scaffold already exists in `backend/`, but its configuration, developer setup, and startup behavior still need verified acceptance evidence.

## What Changes

- Complete and verify the existing Python 3.13 / Poetry 2.x scaffold, retaining its entry point, application factory, and router layout.
- Establish documented defaults, supported configuration overrides, fail-fast validation, and xSyncrAI naming while preserving existing `SYNCRAI_` settings.
- Retain `/health` and `/health/live` as process-liveness endpoints with a stable response; verify documentation and OpenAPI availability.
- Verify installation from the lockfile, focused automated checks, and local startup; address only demonstrated gaps.
- Record implementation changes and acceptance evidence in `tasks/xSyncrAI-001.md` and update tracking consistently when its status changes.

## Capabilities

### New Capabilities

- `application-api-runtime`: Local application startup, validated configuration, process health, and API discovery. This is the first maintained specification of behavior already partly implemented in the scaffold.

### Modified Capabilities

None. The project currently has no maintained OpenSpec capabilities.

## Impact

The implementation scope is `backend/` source, tests, environment example, dependency metadata/lockfile, Make targets, and setup documentation as necessary. Task evidence lives in `tasks/`; status changes must agree with the delivery backlog Markdown and JSON. No breaking API change is intended.

Database integration/readiness, authentication, CORS integration, UI, workflow API, workers, shared business contracts, uploads, reconciliation, Docker Compose, and repository extraction are outside this change. No new external service or dependency is assumed necessary.
