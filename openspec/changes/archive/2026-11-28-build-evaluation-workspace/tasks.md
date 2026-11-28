# Tasks

## 1. Publication contract and storage

- [x] 1.1 Define strict versioned aggregate report models and labeled development examples for measured zero, undefined, unmeasured, failures, CSV/PDF, action stages and shared checks; verify schema rejection and denominator/arithmetic tests, and document the 064 producer interface.
- [x] 1.2 Add explicit application migration and dedicated publisher capability with runtime SELECT-only report access; verify upgrade/downgrade and actual restricted-login denial of publication mutation and label reads, and document provisioning/rollback.
- [x] 1.3 Implement atomic evaluator-only report import with same-organization batch validation, bounded input, immutable digest and idempotent retries; verify malformed/private fields, conflicting run identities, cross-organization associations and partial-write rollback tests, and document the runnable import command.

## 2. Authorized read APIs

- [x] 2.1 Implement organization run discovery/detail with bounded keyset pagination, current membership checks, no-store and safe errors; verify owner/reviewer/viewer reads, revoked/foreign access, invalid queries, stable pagination and database-failure integration tests.
- [x] 2.2 Extend batch evaluation to read only eligible explicit batch slices while preserving the exact unavailable response; verify cohort-only reports cannot populate batch metrics, missing publications remain null and operational summaries remain unchanged.
- [x] 2.3 Publish HTTP schemas/examples and update pinned consumers and backend summary documentation; verify `backend/.venv/bin/python scripts/contracts.py check` and the relevant backend test/verification commands against both unavailable and measured responses.

## 3. Evaluation workspace

- [x] 3.1 Add bounded validated evaluation transport and organization/session lifecycle handling; verify tests reject malformed/oversize/wrong-scope reports and ignore late responses after organization change, abort or logout.
- [x] 3.2 Replace the Evaluation placeholder with mock-aligned heading/cards, URL-backed run/path/stage selection, sample context and category/failure breakdowns; verify keyboard, reload/back, zero/null/undefined/error/retry states and separate unavailable review activity in component tests, and document page behavior.
- [x] 3.3 Verify real browser desktop and 390px layouts against `mocks/index.html` evaluationPage and the current theme; record screenshots plus focus, wrapping, selectors, no-publication, failures and context-switch evidence using explicitly labeled development reports.

## 4. Integrated verification and acceptance handoff

- [x] 4.1 Exercise privileged publication through API and browser in a disposable environment, including restart persistence, idempotent retry and tenant isolation; record evidence and confirm runtime roles never read labels or publish.
- [x] 4.2 Run frontend `npm run check` and `npm run build`, relevant backend/database checks, contract checks, strict OpenSpec validation, backlog consistency and scoped link/diff checks; record actual commands/results and limitations in the story task record.
- [x] 4.3 Deliver the validated 064 report example/schema and producer instructions, explicitly labeled as development verification; record publication/UI readiness separately from the still-pending real held-out acceptance requirement without marking 059 Done.

## Workflow follow-up

- 064 runs and scores the sealed cohort under its own authorized workflow, then publishes a genuine independent report through this contract.
- Verify 059 real-result acceptance in the browser after 064 publication, recording actual sample sizes and failure breakdowns before claiming full story completion.
- Request review and archive only after applicable acceptance evidence exists; no archive or held-out execution is started by this proposal.
