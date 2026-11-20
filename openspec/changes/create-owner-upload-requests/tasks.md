# Tasks

## 1. Owner invitation boundary

- [x] 1.1 Add strict command and private response projections, owner-only guarded routes, digest-only creation and context-bound keyset pagination; verify HTTP and model tests.
- [x] 1.2 Add narrow transactional creation migration and catalog expectation; verify real PostgreSQL role denial, atomicity, digest/expiry, scoped reads and audit lineage.
- [x] 1.3 Document the delivered API, one-time token and downstream limitations; verify guide examples and links.

## 2. Contract and delivery verification

- [x] 2.1 Publish additive 8.3.0 candidate and synchronized consumer snapshots; verify compatibility and immutable release checks.
- [x] 2.2 Run backend format/lint/test checks and strict OpenSpec/backlog checks; record results and platform limitations.
- [x] 2.3 Commit scoped implementation and open a separate draft PR with exact base, verification evidence and remaining review gates.

## 3. Independent-review cursor correction

- [x] 3.1 Reproduce malformed cursor key types through HTTP, require string keys before parsing and add 12 correlated/no-store error regressions; verify the 46-test invitation suite.
- [x] 3.2 Run all 12 malformed-key cases through actual owner HTTP/database authority and preserve valid pagination and row counts; verify PostgreSQL 18.6 acceptance, backend and contract checks.

## Workflow follow-up

- Independent review and owner/Mike review before merge. Do not archive or merge as part of this change.
