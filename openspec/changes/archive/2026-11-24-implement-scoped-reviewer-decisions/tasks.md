# Tasks

## 1. Decision contract and semantic policy

- [x] 1.1 Add strict bounded decision command, receipt, context and read models with contract examples; verify action-specific scope rules, rationale/basis limits, duplicate IDs, unknown fields and canonical retry fingerprints in focused model tests.
- [x] 1.2 Implement versioned semantic resolution-basis construction from retained checks and evidence lineage; verify unchanged runs with different run/node IDs compare equal while material value, source/correction, rule and candidate/participation changes do not, and document the canonical fields/version.
- [x] 1.3 Implement a shared complete-case eligibility/outcome evaluator; verify partial price resolution leaves quantity open, missing/unsupported/processing/uncertain checks prevent closure, stale resolve fails and the last eligible business resolution yields human_resolved without changing check facts.

## 2. Restricted persistent publication

- [x] 2.1 Add the next application migration with durable command receipts, request-more targets, resolution-basis storage and narrowly granted lock/publication functions; verify upgrade/downgrade/catalog checks in disposable PostgreSQL and denial of direct app/workflow writes, cross-tenant access and non-owner function calls. Document explicit deployment and retained-history rollback limits.
- [x] 2.2 Publish resolve/reject/request_more effects, case version and one event atomically using existing lock ordering; verify database fault injection after intermediate inserts, one-version concurrent writers, same-key same-payload replay after case advancement and changed-payload conflicts.
- [x] 2.3 Validate scope/evidence references and action state in the authoritative transaction; verify mixed valid/invalid scopes roll back, input scopes can be request targets but cannot be resolutions, rejected cases refuse fresh actions, and rejection/request_more work with stale analysis at the current version.

## 3. API and inspection

- [x] 3.1 Add the owner-only protected POST and decision-context routes through the existing authorization transaction; verify session/Origin/CSRF, reviewer/viewer/client/workflow denial, revoked membership, foreign case non-disclosure, body limits and safe error envelopes with API tests.
- [x] 3.2 Add bounded decision list/detail and context pagination with current-version fences; verify original receipts after restart, stable actor/scope/evidence history, stale cursors, full-case eligibility despite paged scopes and continued authorized history/rationale inspection.
- [x] 3.3 Export the next HTTP contract candidate/examples and document the delivered decision endpoints, local-only information requests and owner authority in backend/architecture contract guides; verify `backend/.venv/bin/python scripts/contracts.py check` and relevant frontend contract compatibility checks without adding decision UI.

## 4. Outcome and analysis integration

- [x] 4.1 Integrate dispositions with effective case detail, queue and summary projections; verify human_resolved remains distinct from auto_cleared, partial resolution stays in review, request_more awaiting-information counts agree and rejected/stale precedence is preserved.
- [x] 4.2 Apply semantic resolution eligibility during existing accepted-result promotion and inspection, retaining immutable observations; verify identical reruns retain valid dispositions, changed evidence/rules/candidates require renewed review and temporary uncertainty suspends then restores applicability without new decisions. Preserve latest v2/v3/v4 import behavior in regression tests.
- [x] 4.3 Integrate rejection with frozen registry authority and conservative peer context invalidation; verify duplicate rejection leaves both originals/history, no peer auto-clear, old registry results cannot close peers, a fresh registry includes the rejection and only explicit supported retention resolution closes the survivor. Verify shared quantity projections remain independently reviewable.
- [x] 4.4 Exercise correction/submission/result-promotion races against all decision actions using disposable database integration tests; verify older results remain historical, rejected cases cannot reopen and expected-version losers leave no partial effects. Record lock-order and regression evidence alongside backend analysis documentation.

## 5. Integrated acceptance and delivery evidence

- [x] 5.1 Run real API/database owner pipeline acceptance with synthetic partial price/quantity, missing PO, stale correction, duplicate rejection/retention and unchanged rerun scenarios; verify persisted outcomes/history across service restart, authorization failures, exact retries and detail/queue/summary agreement without paid providers.
- [x] 5.2 Run affected backend/migration/contract regression suites, strict OpenSpec validation, backlog consistency and diff/link checks; record exact commands/results and limitations in tasks/xSyncrAI-040.md, keep task/index/backlog status consistent with demonstrated delivery and leave UI/041 completion unclaimed.

## Workflow follow-up

- After implementation and required review, request the separate sync/archive workflow. This proposal neither starts implementation nor authorizes commit, push or archive.
