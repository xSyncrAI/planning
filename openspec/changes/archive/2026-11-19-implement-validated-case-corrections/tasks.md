# Tasks

## 1. Contracts and validation

- [x] 1.1 Add closed bounded command/receipt models and explicit header/line allowlists, null/omission semantics, duplicate-target/key rejection and exact decimal validation; verify focused parser/model tests including excess precision, unchanged formatting and structural-edit denial.
- [x] 1.2 Publish an additive correction/history contract candidate and synchronized consumer snapshots without rewriting releases; add executable success, no-op, replay, access, ambiguity and conflict examples, document endpoint limits/errors and verify contract tooling and aggregate `backend/.venv/bin/python scripts/contracts.py check`.

## 2. Immutable correction persistence

- [x] 2.1 Add forward migration for command receipts, operation lineage and revision-link membership plus batch context generation with composite references, immutability, indexes and forced RLS; verify empty/populated upgrade and harness-only downgrade/re-upgrade, and document rollout/forward rollback in database guidance.
- [x] 2.2 Implement controlled legacy membership backfill with explicit unknown historical membership and new-producer requirements; verify populated current/historical fixtures, immutable request/result preservation and no GET backfill.
- [x] 2.3 Add narrow owner-authorized publication capability and protected read access; verify direct restricted-role reviewer/viewer/client/foreign/forged-actor denial and immutable-record rewrite rejection in real PostgreSQL.

## 3. Atomic command and evidence validation

- [x] 3.1 Implement OwnerRouter POST with CSRF and owner-only checks, current authority, batch-before-cases locks, scoped canonical retry fingerprint, replay ordering and stable errors; verify revoked replay, changed payload, stale version, rejected case and no-op receipts through HTTP.
- [x] 3.2 Validate final effective link sets against typed relations, batch ready membership, citations and current security/normalization authority; verify foreign/unsafe/excluded targets, singleton constraints, ambiguous references, coherent combined edits and incompatible-link demotion.
- [x] 3.3 Publish copied header/line revision, immutable link membership, before/after operation provenance, safe event and receipt atomically with one CAS version transition; verify stable line IDs, unchanged fields, original/raw/reference preservation and injected rollback.
- [x] 3.4 Implement freshness transitions retaining accepted analysis/history and actual processing state; verify cleared-to-stale, never-analyzed pending, no new run/dispatch and peer-case stale marking, rejected-peer preservation, batch context generation, peer concurrency and old request revision/context fencing expectations; document the 038/039 producer/import handoff.

## 4. Bounded inspection and provenance

- [x] 4.1 Add guarded paginated correction/revision detail and operation/provenance fragments, and select current effective evidence membership in existing reads; verify deterministic traversal, version-bound cursor conflicts, historical links, exact values and private metadata exclusion.
- [x] 4.2 Document API examples and the mock Harbor correction/history mapping, distinguishing separate future rerun/clearance and UI work; verify examples against disposable HTTP cases and retain existing frontend read-contract compatibility checks.

## 5. Integration acceptance and tracking

- [x] 5.1 Extend a disposable PostgreSQL acceptance harness based on `database/verify_cases.py` for correction→revision→stale→history, concurrent equal/different keys, competing edits, authority/security races, rollback and cleanup; verify nonzero failure reporting and unchanged unrelated business-row fingerprints.
- [x] 5.2 Run backend required checks, migration/case/content/provenance regressions, aggregate contracts and relevant frontend consumer checks; record exact commands, platform and limitations without claiming application analysis integration or browser correction acceptance.
- [x] 5.3 Reconcile task/index/backlog implementation status from verified evidence, run strict change validation, backlog consistency, local-link and whitespace checks, and leave review/archive as explicit follow-up.
