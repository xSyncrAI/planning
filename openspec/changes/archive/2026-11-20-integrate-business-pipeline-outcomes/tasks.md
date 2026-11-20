# Tasks

## 1. Integrated contracts and frozen mapping

- [x] 1.1 Publish closed `durable-business-v2` / `application-source-v2` input, capability, status and rich result schemas plus pinned independent consumers; verify aggregate HTTP contracts and rejection of unknown versions, labels, foreign identities and deterministic-mode provider metadata, preserving old releases.
- [x] 1.2 Implement the reversible application-to-046/047 adapter over complete frozen registry/reference context, stable source-row/line identities, effective corrections and confirmed links; verify real 039 hydrated envelopes including equal-byte occurrences, missing tax, repeated printed lines, EML citations and stale/foreign authority rejection.
- [x] 1.3 Implement canonical target/shared check and provenance mapping plus bounded serialization; verify same snapshot/rule findings compare equal across distinct target requests and reversed entry order, and capacity overflow fails without dropping or splitting context. Document the version/identity mapping and supported intersection in the workflow/backend guides.

- [x] 1.4 Extend future application snapshot publication through a forward migration to freeze scoped rejection decision/actor/authority/time/rationale; verify publication with and without rejected members, missing-authority rejection, unchanged historical snapshots and legacy mapping failure without authority. Document explicit rerun recovery.

## 2. Real business orchestration

- [x] 2.1 Compose delivered extraction, matching, reconciliation and explanation runners into the integrated graph with one execution budget; verify clean, price, quantity, duplicate, missing-field, unresolved-link, unsupported-unit and correction examples produce actual checks and grounded sentences with zero provider calls.
- [x] 2.2 Add final semantic and round-trip validation of complete coverage, check facts, exact source/correction lineage, participants and rendered claims; verify changed comparisons, missing checks, invented sentences, cycles and foreign citations cannot emit completed results.
- [x] 2.3 Enforce one deadline/provider budget across nested replay, mapping and serialization; verify controllable timeout/cancellation and offline explanation-fallback behavior without budget resets. Preserve standalone false-eligibility contracts and run existing 044/046–049 walkthroughs; document the integrated invocation and sanitized failures.

## 3. Durable business execution

- [x] 3.1 Add a forward workflow migration with frozen SQL/catalog for typed business jobs, business-capable worker heartbeat and separate business output capacity; verify clean/populated upgrades preserve skeleton jobs/results, unknown job kinds fail safely, and no published migration is edited.
- [x] 3.2 Implement authenticated v2 business submit/status/capability with immutable replay and cross-kind conflict behavior; verify lost acceptance, exact retry, changed payload, unavailable worker/schema, bounded bodies/responses and independent old skeleton/diagnostic routes.
- [x] 3.3 Extend the durable store/supervisor/isolated child by explicit job kind; verify independent renewal, lost lease, expiry during lock waits, crash/restart recovery, three-execution retry cap, deadline termination/reaping and sanitized observations using disposable PostgreSQL and actual subprocesses.
- [x] 3.4 Wire business-capable readiness and runtime-only configuration into existing Compose/demo lifecycle; verify worker outage and restoration, private mounts/credentials, retained jobs across restart and reset quiescence. Update workflow/localdev guides with explicit upgrade and disabled-mode behavior.

## 4. Application policy and guarded promotion

- [x] 4.1 Implement versioned independent application coverage validation over supported immutable policy/input structure, including conditional diagnostics and confirmed-link completeness; verify omitted/empty/duplicate/unknown check sets are invalid, complete blocked results yield review, and complete passes alone yield auto-clear without workflow flags or payment authority.
- [x] 4.2 Add a forward app migration with frozen SQL/catalog for recoverable promotion scheduling/claims and narrow read/promote/fail helpers; verify populated legacy v1 rows remain non-promotable, generic import remains revoked, no direct case writes are granted to sync, and supported evaluator/result bindings and mandatory coverage gates are enforced.
- [x] 4.3 Implement atomic acceptance projection into result/check/shared-participation/issue/provenance/explanation storage and guarded current-state updates; verify normalized rows resolve through existing case queries, shared conflicts roll back, and repeated promotion changes case version/history once.
- [x] 4.4 Add the bounded promotion loop to sync, independent of HTTP delivery claims, with durable retries/errors and terminal historical/invalid dispositions; verify crash after storage, crash after acceptance, concurrent promoters, lost ownership and lock-wait expiry recover without workflow rerun or duplicate effects.
- [x] 4.5 Exercise correction, context, policy, security revocation, active-request replacement and decision/rejection races against real transactions; verify obsolete output remains historical, rejected cases never reopen, unchanged failed reruns preserve accepted current state, and revocation writers serialize with promotion authority checks. Document policy provisioning, promotion recovery and retained-data rollback in backend/database guides.

## 5. Accepted outcome inspection and workspace

- [x] 5.1 Project actual accepted checks, issue codes, shared findings and metadata into current scoped case reads; add versioned bounded explanation/claim access where needed. Verify pagination, price/quantity/missing/duplicate/unsupported classification, shared exposure deduplication, source/correction navigation and foreign-reader denial with pinned consumer contracts.
- [x] 5.2 Extend existing read-only case and batch execution displays to show real grounded explanations/checks and distinguish completed, promotion-pending, accepted review/clearance, historical and failed states; verify loading/error/empty states, source links, organization changes and no reviewer mutation controls. Record the Batches/queue/case mock mapping and deferred PDF gap in frontend documentation.

## 6. Connected verification and review evidence

- [x] 6.1 Add a harness-owned real Linux/Compose owner flow: upload/scan/normalize/finalize/start CSV/EML, execute 046–049 durably, accept outcomes and navigate persisted checks/explanations. Verify a clean auto-clear, discrepancy/uncertainty review, shared shortfall, duplicates, correction/rerun, browser-close independence, outages/restarts and owned cleanup with neighboring-resource sentinels; do not use a business-result contract peer as success evidence.
- [x] 6.2 Run backend/workflow `make check POETRY=.venv/bin/poetry`, frontend Node 24 `npm run check`, aggregate `backend/.venv/bin/python scripts/contracts.py check`, relevant disposable database verification (`database.verify`, `database.verify_workflow`, `database.verify_sync` and the integrated promotion harness), localdev tests and diagnostic connectivity smoke; record actual counts, failures, limits and screenshot review without claiming 069 or held-out completion.
- [x] 6.3 Validate the completed change with `openspec validate integrate-business-pipeline-outcomes --strict`, backlog consistency, local Markdown links and diff whitespace; update only 050's task/index/backlog status from actual evidence and record review limitations. Leave prerequisite reviews and deferred stories unchanged.

## Workflow follow-up

- User review and a separately requested archive/sync workflow follow verified implementation; no commit, deployment, push or automatic next workflow is included.
- 069 remains the final connected-demo verification gate; 042/053 own summary APIs and Overview. Persistent PDF/client intake and full reviewer workspace remain later agreed MVP work.
