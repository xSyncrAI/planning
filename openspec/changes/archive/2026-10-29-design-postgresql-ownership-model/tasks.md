# Tasks

## 1. Ownership, identity and access design

- [x] 1.1 Create `docs/architecture/xSyncrAI-PostgreSQL-Data-Model.md` with story/source links, confirmed versus proposed choices, ownership matrix and ERD; verify coverage of every 005 acceptance area and explicit separation from 006 deployment.
- [x] 1.2 Define the account/membership/session/token and client-intake column dictionary with global email uniqueness, tenant composite FKs, secret verifiers, expiry and request-wide attempt state; add matching reference SQL in `docs/architecture/ddl/001-ownership.sql` and `002-app.sql` and verify two-org/multi-membership and cross-org negative fixtures in an isolated PostgreSQL environment.
- [x] 1.3 Define and author RLS/grants plus narrow pre-auth, organization-bootstrap, client and worker access capabilities in `004-access.sql`; document trusted context, transaction-local lifetime and nonrecursive membership lookup, and verify missing context, connection reuse, revoked membership, client substitution, worker restrictions and evaluation denial as non-owner roles.
- [x] 1.4 Update the maintained accounts design with confirmed global identity/membership boundaries and link to the dictionary; verify 009's onboarding, normalization review and session/transport choices remain explicitly outside implementation here.

## 2. Evidence and business interpretation design

- [x] 2.1 Extend the ERD/dictionary and `002-app.sql` with batches, occurrence/document/raw-row identity, findings, scoped idempotency and staged-file lifecycle; verify identical bytes in distinct occurrences survive, same-key retries are representable, conflicting headers/receipt keys and repeated line numbers are preserved without silent selection.
- [x] 2.2 Define typed invoice header/line revisions and supplier/PO/receipt versions, link state and all fixture §6 fields including item codes; verify FK consistency and absence of supplier/invoice-number uniqueness, and crosswalk source namespace/length proposals to 016 M2/M4/M9.
- [x] 2.3 Add finite exact-decimal domains, range/scale checks and raw-classification storage; verify trailing zeros, meaningful excess precision, negative unsupported values, missing tax, non-finite inputs and over-limit values without coercion, documenting M1 bounds and derived-value capacity.
- [x] 2.4 Add immutable provenance/source associations with cited raw and normalized text and source-specific locations; verify CSV record/column, PDF page without boxes, EML offsets and correction history shapes against 016 M8.
- [x] 2.5 Add stable issues, observations, scoped decisions/evidence and append-only case/security audit; verify scope/history integrity, same-issue reruns, uncertainty suspension/reactivation representation and prohibition on deleting decision history, documenting which applicability checks remain service-owned.

## 3. Analysis, execution and transaction design

- [x] 3.1 Define immutable batch snapshots, case/context/concurrency versions, rule sets, analysis requests, mutable delivery metadata and accepted-result pointers; verify old snapshot references remain immutable and pointer constraints cannot link another case/org; document lock order and atomic invalidation/request/import recipes.
- [x] 3.2 Define snapshot-analysis execution, unique shared PO-line results and participation links; verify two invoice cases can reference one 30-unit shortfall without multiplying its metric and different execution/rule identities cannot collide.
- [x] 3.3 Author `003-workflow.sql` for jobs/attempts and eligibility/lease indexes without cross-schema FKs; verify unique request identity, lease fencing/expiry predicates and role isolation, documenting bounded retries and commit-before-network behavior for 045.
- [x] 3.4 Document and exercise reference SQL transactions for atomic code consumption, resend counters, one-time finalization, expected-version writes and repeated import using isolated concurrent sessions where needed; record observed guarantees separately from middleware/worker behavior still requiring downstream service tests.

## 4. Integrated verification and review handoff

- [x] 4.1 Complete `docs/architecture/ddl/README.md` and `verify.sql`, then execute all ordered reference SQL and positive/negative fixtures against a uniquely named disposable PostgreSQL 18 environment; record version, commands, results, rollback/cleanup and catalog checks without changing the existing `xsyncrai` database.
- [x] 4.2 Reconcile the maintained architecture's generic reference/evaluation table suggestions with the final ERD and link design sources; verify all relative links and that no scaffold/runtime completion is claimed.
- [x] 4.3 Record a concise M1–M9/R1/O1/O3 crosswalk and actual review/alignment outcomes in the data-model document and linked task; leave unconfirmed interfaces pending, obtain user ERD/DDL review before 005 completion and do not change 016's status or assert other owners' agreement without evidence.
- [x] 4.4 Run strict change/all-spec validation, backlog consistency, local-link checks and `git diff --check`; synchronize only 005's authorized delivery status/task/index and report 006/008/009/019 handoff limitations without starting those workflows.

## Workflow follow-up

- After user review, use the archive workflow only when explicitly requested. Story 006 implements migrations/deployed roles from the reviewed design; it is not part of this change's apply.
