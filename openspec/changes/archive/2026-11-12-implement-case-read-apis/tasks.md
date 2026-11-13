# Tasks

## 1. Contract and projection foundation

- [x] 1.1 Add bounded case collection/detail/continuation schemas and exact filter/state/error mappings to an additive candidate contract; verify examples for pending, stale, rejected and failed unchanged reruns with contract checks and preserved historical releases.
- [x] 1.2 Implement shared state/amount/unknown projection helpers without reconciliation rules; verify focused tests for exact decimals, null discrepancy, check execution meaning, rejection precedence and absent analysis.
- [x] 1.3 Document organization-explicit routes, query semantics, cursor bounds and the 038 initial-case producer handoff in backend/architecture guidance; verify examples agree with exported schemas and no other story acceptance/status is changed.

## 2. Authorized collection reads

- [x] 2.1 Implement transaction-authorized case queries and OwnerRouter list endpoint with composable filters, literal bounded search and keyset cursors; verify real restricted-role PostgreSQL tests for read roles, foreign/unknown scope, revocation, equal-time rows, combined filters and insertion between pages.
- [x] 2.2 Add strict parameter/cursor validation and whitelisted response serialization; verify duplicate/unknown parameters, foreign/filter-mismatched cursors, maximum pages, safe 503 and empty-success distinction. Document live-list pagination limits with executable examples.
- [x] 2.3 Verify query plans and runtime privileges on representative synthetic data; add only justified forward indexes/grants if needed, with populated upgrade/guarded rollback tests and migration documentation, leaving frozen historical assets intact.

## 3. Case detail and lineage

- [x] 3.1 Implement consistent-snapshot detail reads and revision/result-bound lines/checks continuations; verify real PostgreSQL tests for concurrent accepted-result/revision changes, 409 restart behavior, incomplete checks, large lines and bounded nested participation/citation traversal.
- [x] 3.2 Implement bounded source-link and chronological history continuations with existing content/provenance links; verify equal-time events, foreign link denial, unknown historical actor data, fenced evidence access and no raw private metadata leakage. Document continuation examples and source-readiness behavior.
- [x] 3.3 Add disposable synthetic case fixtures and acceptance checks proving all GETs leave cases/revisions/links/requests/decisions/events unchanged and finalized pre-case evidence remains absent from case lists; verify no fixture/runtime inputs contain evaluation labels and no persistent developer database is used.

## 4. Integration and review evidence

- [x] 4.1 Run backend service checks and real PostgreSQL case verification plus affected authorization/intake/content/provenance regressions; verify maximum serialized response bounds, unavailable capabilities and database-free diagnostic startup. Record commands/results and material limits in the task record.
- [x] 4.2 Regenerate synchronized contract consumer snapshots and run aggregate compatibility/export/consumer checks plus affected frontend/workflow checks; verify no model credentials or live workflow calls are needed.
- [x] 4.3 Validate OpenSpec strictly, generated-backlog consistency, local links and scoped diff; verify task/index status reflects actual delivered evidence and queue/detail mock data needs are mapped without claiming frontend or later writer-story completion.

## Workflow follow-up

- Review the additive contract candidate and runtime evidence before a separately requested sync/archive.
- Plan 038's initial case/revision publication with finalized included evidence and its existing client/start-analysis dependencies; this change does not implement or complete 038.
