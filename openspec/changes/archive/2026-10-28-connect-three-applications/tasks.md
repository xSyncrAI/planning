# Tasks

## 1. Application diagnostic contracts and configuration

- [x] 1.1 Add application-local request/result models matching the existing workflow demo, with strict field/version/message/result validation; verify focused tests for accepted input and every rejected input category without importing workflow modules.
- [x] 1.2 Add validated workflow base URL and finite positive timeout settings with defaults and environment precedence; update `.env.example` and backend README, and verify configuration tests plus independent startup/liveness regression tests.
- [x] 1.3 Promote HTTPX to a backend runtime dependency and update the lockfile; verify `poetry check --lock` and a clean locked install without changing other service environments.

## 2. Workflow client and application route

- [x] 2.1 Add the lifespan-managed asynchronous workflow client and POST `/api/v1/demo-runs`, with one dispatch, disabled redirects/environment proxies, finite HTTP and overall deadlines, bounded response reads, and cleanup; verify exact outgoing payload/path, validation-before-dispatch, and client lifecycle with injected transport.
- [x] 2.2 Validate upstream result shape, UUID, and normalized message and map failure categories to the design's generic correlated responses; verify success, mismatch, malformed/oversized response, non-200, connection error, HTTP timeout, and overall deadline without exposing upstream bodies or input.
- [x] 2.3 Document the application diagnostic contract, error examples, settings, timeout/correlation limitations, and sample curl in backend README; verify `make check`, OpenAPI discovery, and sample requests against the running service.

## 3. Frontend routing and diagnostic interaction

- [x] 3.1 Add `/api` proxies for Vite dev and preview with a config-only alternate target; document local routing/override behavior in frontend README and verify installed Vite configuration types plus checks/build.
- [x] 3.2 Add an Overview Development connectivity panel and typed relative-URL API client, preserving the business placeholder; verify new UUID per submission, input validation, no automatic call, loading/duplicate prevention, response validation/correlation, failure/retry, stale-success clearing, and unmount handling with focused UI tests.
- [x] 3.3 Refine affected scaffold tests and frontend README to distinguish real diagnostic results from unfinished business features; verify all six routes, independent navigation with services absent, responsive/keyboard behavior, `npm run check`, and `npm run build`.

## 4. Three-service verification and task evidence

- [x] 4.1 Follow the documented three-terminal setup and trigger real graph execution from the browser in dev and built preview; record normalized result, request UUID propagation, and exact commands/results in the task record without treating intercepted/stubbed requests as live evidence.
- [x] 4.2 Verify stopped workflow and stopped backend failures, alternate local ports, preserved liveness/navigation, keyboard operation, and 390px layout; record outcomes and stop all verification servers started for the task.
- [x] 4.3 Confirm delivered scope against xSyncrAI-004 acceptance, update concise task/index/JSON status only with evidence, regenerate backlog Markdown, and verify `python3 scripts/render_backlog.py --check`, OpenSpec strict validation, local links, and `git diff --check`; preserve other story statuses and identify any pending review.

## Workflow follow-up

- Review implementation and verification evidence before requesting archival.
- Archive/sync through the project workflow when requested; commit and push only when separately authorized.
