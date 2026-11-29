# Tasks

## 1. Capacity and versioned contracts

- [x] 1.1 Add mirrored new CSV request/result/capability contracts with finite parent and child bounds; verify identical service schemas, valid 100-case data, 101/1,000-case rejection, byte/line/reference limits and unchanged legacy/PDF contracts.
- [x] 1.2 Add a shared workload/capability calculation for readiness and submission; verify matching three-case legacy configuration is blocked before dispatch and new supported capacity agrees at readiness/admission, including configuration races.
- [x] 1.3 Document the supported envelope, active capability and distinct upload/analysis limits in owning backend/workflow guides; verify examples against contract fixtures without provider calls.

## 1A. Versioned internal stages

- [x] 1A.1 Add compact CSV extraction/matching/reconciliation stage contracts that share reference evidence and support up to 20,000 repeated CSV fields; verify 100 invoices and one 1,000-line invoice, explicit byte/line bounds, corrupted membership and unchanged legacy schema rejection.
- [x] 1A.2 Implement source-aware CSV stage execution and semantic replay using the new contracts; verify all fields and correction lineage against original bytes, reject forged references/results and record truthful methods with zero paid calls in tests.
- [x] 1A.3 Document stage version selection and shared-evidence replay, and verify compact payload sizes/performance for both boundary fixtures before executor wiring.

## 2. Durable orchestration and provider accounting

- [x] 2.1 Add an additive migration for parent snapshot and child task/receipt lifecycle, with tenant roles and immutable membership; verify migration/catalog checks, foreign-role denial and exact parent membership under concurrent admission.
- [x] 2.2 Implement fenced child matching claims and validated reusable observations with at most three target cases per child; verify crash recovery, duplicate execution, corrupted receipts, changed configuration and explicit failed-member accounting.
- [x] 2.3 Connect child dispatch to atomic parent-batch/run provider reservations; verify last-call races, uncertain dispatch retention, retries and unchanged authorized spending/request limits using controlled providers.
- [x] 2.4 Document job lifecycle, finite resources and operational recovery; verify the documented restart preserves completed observations and cleanup affects only the owned project.

## 3. Complete-context results and import

- [x] 3.1 Implement bounded deterministic reconciliation from the complete frozen observation registry with reusable results; verify 100-case performance within declared job limits without rerunning the full pipeline per target case.
- [x] 3.2 Preserve duplicate/shared-demand rules, unknown/rejected members and shared finding identities; verify cross-child duplicate identities, a two-by-40 demand/50 receipt shortfall and failed sibling uncertainty with no unsafe local clearance.
- [x] 3.3 Add semantic replay and per-case import for the new version; verify forged facts/citations, omitted participants, idempotent reimport, correction races, lease loss and historical/current promotion using real database verification.
- [x] 3.4 Document the new transport, replay trust boundary and rollback; verify frozen legacy jobs still complete without reinterpretation and disabling admission retains accepted history.

## 4. Owner experience

- [x] 4.1 Display actionable capacity/budget reasons and active counts/limits in the existing intake readiness panel; verify disabled Start for over-capacity batches and race-time submission reasons in frontend tests.
- [x] 4.2 Aggregate parent/child progress into existing batch progress with truthful queued/completed/failed/stale counts; verify worker interruption and partial failure never appear as complete success in API and browser checks.
- [x] 4.3 Update manual demo instructions for one large upload with internal bounded processing; verify existing budgets are preserved and the previously finalized supported batch can be newly submitted without re-upload solely for capacity.

## 5. Integrated acceptance

- [x] 5.1 Run the generated 100-invoice/four-CSV set through isolated real services with controlled providers and desktop/mobile readback; verify all 100 cases, ten intentional price differences, complete context, bounded resources and owned cleanup. Record platform, durations and actual calls rather than claiming live acceptance.
- [x] 5.2 Run 101/1,000-invoice boundary, cross-group duplicate/shared-shortfall, restart, budget exhaustion and stale-correction acceptance; verify no over-capacity dispatch, no duplicated provider calls for completed observations and no incomplete batch reported successful.
- [x] 5.3 Run relevant existing small-batch, PDF and owner-acceptance regressions, strict OpenSpec validation and diff formatting checks; record remaining limitations and keep independent heldout evidence separate.

## Workflow follow-up

- Map the new functional scope to an explicitly allocated backlog story before delivery tracking; do not silently expand 064 or 069.
- A separately authorized live smoke requires explicit provider settings and remaining request/spend ceilings; offline acceptance does not establish live-provider acceptance.
- Review before separately requested archive/spec synchronization.
