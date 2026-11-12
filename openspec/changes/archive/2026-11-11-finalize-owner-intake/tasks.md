# Tasks

## 1. Persistent finalization boundary

- [x] 1.1 Add the application migration after app_0011 for immutable receipts, document dispositions, scoped uniqueness, linkage, forced RLS and restricted publication authority; verify fresh/populated upgrade and tenant/capability denial in a disposable PostgreSQL finalization verifier.
- [x] 1.2 Implement atomic finalization under current authority with batch/document/attestation/fence locks and transactional safe audit lineage; verify mixed-file exclusion, full rollback, one receipt/event under concurrent writers and attestation/fence races against PostgreSQL.
- [x] 1.3 Document explicit migration and retention-preserving rollback in database/README.md; verify downgrade/re-upgrade on disposable empty state and refusal to erase populated finalization history.

## 2. API and closed-batch compatibility

- [x] 2.1 Add bounded finalization request/response schemas, protected POST endpoint and durable canonical-set replay; verify 201/200, reordered-set equality, changed-key/payload conflicts, invalid UUIDs/duplicate sets, 413/422 bounds, current role/CSRF/Origin checks and cross-tenant denial.
- [x] 2.2 Gate both new upload reservation and admission on staging while preserving existing admitted-operation replay; verify initial transfer versus finalization races, active replay compatibility, exact original mapping after exclusion and no new bytes for closed-batch new keys.
- [x] 2.3 Extend authorized batch/audit inspection with receipt and disposition without removing failure/cleanup/normalization metadata; verify restart persistence, safe metadata, read roles and no fabricated case or business outcome.
- [x] 2.4 Publish the versioned HTTP contract candidate/snapshots and intake API examples with migration guidance, exclusion rules, error codes and 054 mock-flow handoff; verify examples and `backend/.venv/bin/python scripts/contracts.py check`.

## 3. Recovery and downstream compatibility

- [x] 3.1 Reuse existing explicit expired-attempt recovery/cleanup, closing only demonstrated gaps; verify partial write/commit failure, expired process recovery, deletion failure retry, crash after removal, live-writer exclusion, hostile filesystem entries and retention of all admitted/excluded evidence.
- [x] 3.2 Preserve validated/finalized eligibility in normalization claims/publication and content/provenance reads; verify pending normalization can complete after finalization, deferred PDF/unsupported TXT remain explicit, changed/missing bytes fail safely and rejected exclusions remain inaccessible.
- [x] 3.3 Update backend/INTAKE.md and owning architecture guidance to distinguish inventory from ready membership and intake readiness from extraction/analysis; verify documented explicit cleanup invocation and local documentation links.

## 4. Integration evidence and tracking

- [x] 4.1 Run backend `make check`, HTTP contract check, focused finalization verifier and relevant intake/validation/normalization/content/provenance PostgreSQL verifiers plus the aggregate database verifier; record actual commands/results and material environment limits in tasks/xSyncrAI-027.md.
- [x] 4.2 Validate the OpenSpec change, check documentation links/diff, and synchronize only 027 backlog/task/index status with demonstrated acceptance using `python3 scripts/render_backlog.py` and `python3 scripts/render_backlog.py --check`; leave dependency review status unchanged.

## Workflow follow-up

- Request review of delivered acceptance evidence; archive only when separately requested after review.
