# Tasks

Implement only the [approved 042 slice](proposal.md); [design decisions](design.md) and [requirements](specs/reconciliation-summary/spec.md) own the contracts. All checks below are pending until apply. Use synthetic, harness-owned disposable targets; do not read held-out data or migrate retained environments.

## 1. Canonical projection and public models

- [x] 1.1 Reuse or minimally extract canonical status/type predicates from case inspection, preserving `business_current`, shared-check participation and request-more semantics; verify existing case-state/filter tests pass and document the shared projection boundary.
- [x] 1.2 Add bounded summary and evaluation models with integer/decimal strings, fixed count groups, coverage and unavailable metric catalog; verify executable model examples reject invalid counts and preserve null evaluation metadata without leaking extra fields.

## 2. Operational summaries

- [x] 2.1 Implement scoped set-based batch/case/state aggregates and both summary routes with snapshot authority and strict query parsing; verify HTTP tests cover unauthenticated/unconfigured behavior, invalid/duplicate queries and route/schema registration; document route and count definitions in a backend summary guide.
- [x] 2.2 Implement review attention counts using distinct cases per queue type and review-status union; verify multi-issue/shared-shortage fixtures count cases once per category and document overlap plus queue filter descriptors.
- [x] 2.3 Implement exact per-currency review totals, missingness union/coverage and empty-set behavior; verify mixed currencies, missing amount/currency, signed totals and exact precision in focused tests and documented examples.
- [x] 2.4 Enforce no-store responses, existing transaction deadlines, 100-currency and 1 MiB caps with complete-or-unavailable semantics; verify timeout/overflow/dependency tests never return truncated or fabricated zero aggregates and document the limits.

## 3. Evaluation availability and additive contracts

- [x] 3.1 Implement the authorized batch evaluation availability route without evaluator connections or label access; verify the complete fixed metric catalog has null values/numerators/denominators and no inferred dataset version for successful synthetic outcomes; document deferred computation/publication.
- [x] 3.2 Publish the next additive immutable HTTP candidate, executable response/error examples and independent pinned consumers using the current release tooling; verify `backend/.venv/bin/python scripts/contracts.py check` passes with historical releases unchanged and document consumer activation.

## 4. Real persistence acceptance

- [x] 4.1 Add `database.verify_summary` with actual restricted-role HTTP sessions for owner/reviewer/viewer, revoked/foreign/missing denial, authorized empty batches and organization scope; verify the command passes on disposable PostgreSQL and document its owned-target behavior and invocation.
- [x] 4.2 Extend that verifier for pending/queued/completed cases, stale clearance, failed unchanged rerun, rejected-stale precedence and policy/security freshness fences; compare partitions and queue-filter counts on stable fixtures and prove reruns do not inflate denominators.
- [x] 4.3 Verify exact mixed/missing-currency coverage, shared-check category deduplication and every supported queue type in PostgreSQL; inspect a 1,000-case query plan within existing deadlines and record the observed plan and limits in verification evidence.
- [x] 4.4 Add concurrency and isolation checks proving a coherent read snapshot, unchanged business-row fingerprints after GETs, runtime evaluation-schema denial and no evaluator/held-out access; verify a real 038/039/050 producer/import-backed outcome setup yields matching summary/queue counts.

## 5. Integration and review handoff

- [x] 5.1 Run backend `make check POETRY=.venv/bin/poetry`, aggregate contracts, focused summary database verification and affected case/pipeline regression harnesses; run frontend/workflow checks for pinned-contract or shared-export changes and record exact results and platform limitations.
- [x] 5.2 Validate the change strictly, check generated backlog consistency and local links/whitespace, and update the linked task/index/backlog with verified delivery status only; verify the 053 handoff names total-versus-completed labels, review amounts, queue filters and deferred evaluation publication without claiming frontend or held-out acceptance.

## Workflow follow-up

- Present implementation and verification for review. Sync/archive only on a separately authorized request; preserve 036's review state and all dependent-story statuses.
