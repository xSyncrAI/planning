# Tasks

## 1. Prerequisite and persistence boundary

- [x] 1.1 Verify delivered 027/036/008 interface compatibility using the November 19 technical review in tasks/xSyncrAI-036.md and current source. Inspect authoritative owner-upload provenance and record concrete integration references; establish missing protected origin proof in task 1.4 and policy setup in 1.5 rather than requiring these new features before implementation. 033 is deferred. Prerequisite In Review status or pending final user acceptance alone is not a blocker; stop only for a concrete missing/incompatible required interface and identify it. Do not mark prerequisite stories Done or claim user approval.
- [x] 1.2 Add the next application migration for immutable submission receipts/request associations, scoped replay and one-time-start uniqueness, version/configuration integrity and minimal runtime grants; verify catalog, populated upgrade, immutable-write rejection and disposable empty downgrade/re-upgrade in a dedicated `database.verify_analysis_requests` harness.
- [x] 1.3 Document explicit migration/activation and retained-data rollback in the database/API guides; verify commands against the disposable target and confirm startup performs no migration or case backfill.
- [x] 1.4 Establish protected batch/occurrence owner-origin attestations from the full creation/admission lineage and write new proof atomically. Verify runtime relabel/relink attempts fail, demonstrable legacy backfill succeeds and ambiguous legacy/client/mixed inputs remain denied; document the proof and migration limits.
- [x] 1.5 Provide explicit organization-scoped versioned policy installation and active selection with immutable definition/fingerprint checks. Verify equal replay, changed-definition conflict, absent/incompatible configuration and submission/selection races in disposable PostgreSQL; document runnable setup commands and prove startup/GET/POST never provision policy implicitly.

## 2. Evidence publication and frozen context

- [x] 2.1 Implement finalized-included membership and current security/normalization/owner-origin readiness checks; verify client-origin, mixed, unclassified, unsafe, excluded, deferred PDF/TXT, failed/unmapped and foreign inputs cause no partial effects, with bounded readiness feedback and documented support limits.
- [x] 2.2 Publish initial case/header/line revisions, provenance and complete effective membership from normalized invoice records; verify missing values, structural findings, identical separate occurrences and case list/detail projections through real persisted fixtures.
- [x] 2.3 Build closed versioned snapshots and server fingerprints with full reference/candidate/registry context and immutable rule/pack content; verify correction lineage, rejection demand exclusion, exact decimals, deterministic ordering, forbidden-key rejection and later-edit immutability. Document the application snapshot and 039 adapter boundary.
- [x] 2.4 Enforce preflight case/line/payload caps and bounded transaction deadlines; verify boundary acceptance and rejection before any publication, and document defaults and safe operational errors.

## 3. Atomic commands and replay

- [x] 3.1 Implement batch-first locking, one-time start receipts, per-case requests/active assignments, pending deliveries and attributable events in one commit; verify equal/changed retry keys, concurrent starts, API restart replay, injected rollback and successful pending publication during workflow outage.
- [x] 3.2 Implement expected-version case reruns with new execution identities, supersession history and unchanged-input snapshot reuse; verify correction races, stale versions, rejected cases, active replacement and preserved accepted freshness/outcome on unchanged reruns. Document retry versus rerun semantics.
- [x] 3.3 Add owner-only POST routes with bounded body reception, current transactional authorization, trusted Origin/CSRF and safe errors; verify actual session/role, foreign-resource, revoked-authority, duplicate-member, timeout/media/size and persistence-outage HTTP cases without network dispatch.

## 4. Inspection and released contracts

- [x] 4.1 Add context-generation inspection and bounded submission/request/readiness metadata routes with current read authority; verify pagination across more than 100 requests, restart recovery, stable receipts, scope/cursor isolation and absence of raw snapshots/private data. Document routes and executable examples in an analysis-request API guide.
- [x] 4.4 Extend readiness with approved configuration, definition fingerprint, context/role eligibility, bounded blockers and committed initial submission discovery. Verify no GET writes, fresh-command configuration conflicts and historical replay after a selection change; document the recovery/readiness contract and safe missing-policy response.
- [x] 4.2 Publish the compatible contract release and update both pinned consumers through existing provenance tooling; verify success/conflict/error examples, explicit required headers, bounded metadata schemas, compatibility comparison and `backend/.venv/bin/python scripts/contracts.py check` without rewriting releases.

- [x] 4.3 Wire the existing owner batch page to server readiness/configuration and the released Start analysis command with fresh CSRF and exact command/key retention in tab-scoped session storage. Verify supported CSV finalization-to-start, denied/deferred/missing-policy feedback, refresh after response loss, commit-after-recovery-read races, explicit same-payload retries, unavailable storage, user/org/sign-out cleanup and filtered View cases navigation. Document recovery behavior; do not invent progress, results or clearance.

## 5. Integrated acceptance and handoff

- [x] 5.1 Extend the disposable harness to exercise real owner upload, validation, normalization, finalization, start, readable cases and pending deliveries plus client-origin/mixed/unclassified denial and real owner browser Start analysis/readiness/error behavior; run `backend/.venv/bin/python -m database.verify_analysis_requests` and verify cleanup failure is nonzero and neighboring environments remain untouched.
- [x] 5.2 Run relevant backend checks, consumer contract checks and existing correction/case/finalization regression harnesses affected by the new producer; record exact results and limitations without claiming workflow execution, import or clearance.
- [x] 5.3 Update task/index/backlog status consistently with evidence, run `python3 scripts/render_backlog.py --check`, strict change validation and local-link/diff checks; verify every acceptance criterion maps to evidence and preserve pending review status where applicable.

## Workflow follow-up

- User reviews implementation before archive. Dispatch/import continues through xSyncrAI-039 under its own proposal; no automatic transition or completion claim.
