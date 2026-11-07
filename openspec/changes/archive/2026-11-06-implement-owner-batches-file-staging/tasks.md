# Tasks

## 1. Intake persistence and wire contracts

- [x] 1.1 Add an additive app migration for operation/attempt lifecycle, canonical payload version, admitted mapping order, tenant FKs/RLS and restricted privileges; verify fresh install, populated prior-head upgrade, disposable downgrade/re-upgrade and catalog parity with `backend/.venv/bin/python -m database.verify` extended for intake.
- [x] 1.2 Define batch creation/inspection, ordered multipart upload and safe 408/409/413/415/422/503 responses under the organization-qualified paths in design D1; publish immutable contract snapshots and verify `backend/.venv/bin/python scripts/contracts.py check` including existing consumers and unchanged foundation semantics.
- [x] 1.3 Document operation transitions, legacy mapping handling, explicit migration/configuration and rollback in the backend/database guides; verify documented setup in a disposable target and local links.

## 2. Guarded batch API and streaming transport

- [x] 2.1 Implement batch creation/inspection through the existing transaction-bound owner guard; verify persistence after restart, creator/org derivation, viewer read/write permissions, foreign/missing 404 equivalence and route inventory with real restricted PostgreSQL HTTP tests.
- [x] 2.2 Add guarded streaming registration with committed pre-body reservation and final transaction-bound reauthorization; verify no eager spool/file-open before authorization, revocation/reset/logout/expiry during transfer, unavailable authority storage, and no long transaction held over body transfer.
- [x] 2.3 Add incremental multipart parsing, declared-format filter and byte/count/header/time/concurrency/disk bounds from D5; test unknown-length chunks, truncated bodies, extra fields, duplicate headers, deadline expiry, aggregate concurrent capacity and exact boundary values.
- [x] 2.4 Document endpoint examples and the new transport guard in backend/AUTHORIZATION.md and the intake guide; verify examples against disposable HTTP endpoints and keep public health/sample diagnostics account-database-independent.

## 3. Private staging, admission and retries

- [x] 3.1 Implement generated-key storage, committed-reservation manifests, exclusive contained writes and durable flush before admission; verify symlink/path attacks, no static access, write/fsync faults and two identical file entries with distinct generated identities.
- [x] 3.2 Implement all-files admission with occurrence/documents/ordinal/audit/operation state committed together; verify second-file failure, final commit failure, restart inspection and zero partial successful mappings or usable documents.
- [x] 3.3 Implement versioned canonical payload fingerprints and replay attempts; verify equal replay after restart/lost response/later validation failure, changed bytes/filename/type/order conflict, concurrent initial/replay requests and distinct ingestions under new keys.
- [x] 3.4 Implement absolute attempt expiry and terminal failure semantics; verify crashes before/after admission, stale writer rejection, failed-key preservation and safe new-key guidance, and document these outcomes with the HTTP examples.

## 4. Recovery and maintenance

- [x] 4.1 Add explicit narrowly scoped cleanup with cross-process writer exclusion, safe generated-root traversal and visible retryable outcomes; verify live/admitted evidence preservation, expired initial/replay removal, missing files, missing manifests, permission failures and unknown-path refusal.
- [x] 4.2 Document maintenance authority, command, retention, failure visibility and interrupted-transfer recovery; verify the command on disposable synthetic files and check logs/responses for paths, credentials, contents and evaluator-data leakage.

## 5. Demo reset before demo file writes

- [x] 5.1 Extend fixed-target reset with attributable evidence inventory, durable removing-files journal, first-unlink destructive boundary and idempotent file/database recovery; verify refusal before destruction preserves rows/files and interruption after every unlink/drop/rename/migration step keeps runtime fenced until recovery.
- [x] 5.2 Register all intake/cleanup writers in stop/quiet checks and preserve target/cluster/volume proof; extend disposable demo harnesses to verify restarted APIs, existing streams, unexpected files, wrong targets, symlinks and neighbor-project/database/private-folder sentinels.
- [x] 5.3 Enable demo business capability/private-root configuration only after reset checks pass; update localdev/README.md, backend guidance and owning account/architecture route references, preserving setup's prepare-only behavior; verify documented upload/inspect/reset on disposable targets and run `localdev/tests/test_demo.py` and `localdev/tests/test_demo_wrapper.py` plus the extended demo acceptance harness.

## 6. Integrated story acceptance

- [x] 6.1 Run backend checks, aggregate contracts and real PostgreSQL authorization/intake verification; demonstrate two synthetic owners creating isolated batches, staging every supported candidate format, stable ordered replay and visible failure without parsing or analysis. Record actual commands/results and evidence limitations in the task file.
- [x] 6.2 Review API behavior against the mock's New batch name/selection/preview flow and deliver a concrete 023/024/054 handoff, explicitly retaining UI/scanning/normalization ownership; verify no premature ready/validated/reconciliation-success state and no evaluation labels in runtime input.
- [x] 6.3 Run strict OpenSpec validation, generated-backlog consistency, local-link and whitespace checks; reconcile only 022 task/index/backlog progress using acceptance evidence, leave 013's broader review status intact, and record remaining manual review before completion.

## Workflow follow-up

- Review the delivered change before a separately requested sync/archive workflow; do not archive or commit automatically.
