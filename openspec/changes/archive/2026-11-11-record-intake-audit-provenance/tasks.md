# Tasks

## 1. Provenance and lineage storage

- [x] 1.1 Add the forward migration, tenant reference target, version/uncertainty context, event lineage, constraints, append-only policies, indexes and catalog; verify fresh/app_0010 populated upgrades, valid empty/EML/unmapped citations, rejected foreign targets and unchanged legacy provenance constraints in a disposable database verifier.
- [x] 1.2 Implement explicit bounded resumable historical adoption and readiness checks; verify interruption/retry, one mapping per reference, unknown legacy context, preserved event/source/typed bytes and no raw-file reads on populated fixtures.
- [x] 1.3 Document explicit migration/backfill activation and rollback in database guidance and backend/INTAKE.md; verify documented commands on harness-owned resources and provenance-guarded downgrade/re-upgrade with atomic downstream-reference refusal.

## 2. Transactional producers

- [x] 2.1 Extend normalized publication to persist provenance from verified references atomically with method/version, exact CSV/Unicode EML locations and linked findings; verify valid, invalid-key, conflicting, missing-field and email-only fixtures with no fabricated identities/confidence.
- [x] 2.2 Add typed lineage and event-specific metadata allowlists to admission/cleanup and validation/normalization claim/outcome writers; verify server-derived owner/service/client context, known request links, safe reason codes and secret/raw-content sentinel exclusion with focused tests and real restricted-role SQL.
- [x] 2.3 Verify producer failure/race behavior using rollback injection, expired competing claims, upload replay, restart, revocation and reset fixtures; assert no partial or duplicate publication and no new cases/readiness/business outcomes.
- [x] 2.4 Update intake and owning architecture documentation for method/uncertainty, recording versus source time and producer atomicity; verify local links and agreement with the implemented schema and producer tests.

## 3. Authorized inspection and contracts

- [x] 3.1 Implement scoped batch audit/document provenance repository queries and read routes with transaction-bound owner/reviewer/viewer authority, RLS, validation gating and no-store correlated errors; verify 401/403/404/503 ordering, revoked/upload-only credentials, foreign/missing equivalence and no original-storage access.
- [x] 3.2 Implement bounded keyset cursors and citation fragment continuation as designed; verify 50/default and 100/max limits, 1 MiB serialized ceiling, complete Unicode reconstruction, equal timestamps, insertion between pages, malformed/wrong-scope cursors and independent page reauthorization.
- [x] 3.3 Verify availability envelopes for pending, failed, deferred, absent and security-ineligible provenance and allowlisted legacy audit projections; ensure raw citations are never disclosed without current validation authority and stored history remains intact.
- [x] 3.4 Publish the API contract candidate and consumer snapshots through existing tooling, add representative responses/pagination/errors and document endpoints in backend/INTAKE.md; run aggregate contract checks and preserve historical release bytes.

## 4. Integrated acceptance

- [x] 4.1 Extend disposable Linux/Compose intake verification through real admission, scanner validation, normalization, audit/provenance reads, restart and resumed backfill; demonstrate tenant denial, malware citation exclusion, CSV/EML round trips, PDF deferred state and bounded large-citation responses without persistent developer data changes.
- [x] 4.2 Run backend make check, relevant focused and aggregate database verifiers and existing workflow/frontend contract checks; record exact results, platform skips and material limitations in the story task record with the mock source/history consumer boundary.
- [x] 4.3 Run strict OpenSpec validation, generated-backlog consistency, local link/artifact containment and whitespace checks; update task/index/backlog consistently to the evidence-supported implementation status while preserving prerequisite review obligations.

## Workflow follow-up

- Request implementation review after apply; specification sync/archive are separately authorized workflows.
