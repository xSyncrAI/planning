# Tasks

Planning for xSyncrAI-069 only. Follow [design](design.md) A01–A10; no 064 dependency. All 27 implementation tasks are complete; full acceptance evidence and review handoff are recorded in the linked story.

## 1. Coverage and command contract

- [x] 1.1 Add the versioned story/scenario manifest with individual entries for every 069 dependency, assertion IDs, evidence classes and owner references; test exact coverage, unknown IDs, missing scenarios and explicit 064 exclusion.
- [x] 1.2 Add the acceptance wrapper and sequential orchestrator with supported tool discovery, full versus diagnostic-stage semantics and bounded stage deadlines; test missing prerequisites, invalid options, partial-run labeling and child failure propagation, and document invocation/prerequisites alongside the command.
- [x] 1.3 Implement run-specific report schema and source/build/lockfile fingerprints including relevant untracked files; test schema validation, changed-source invalidation, redacted failures and exclusion of generated artifacts, and document report fields.

## 2. Owned lifecycle and runner adapters

- [x] 2.1 Implement ownership registry, unique ports/projects, process-group signal handling and bounded teardown; verify startup failure, child timeout and SIGINT/SIGTERM remove only owned resources and preserve a sentinel.
- [x] 2.2 Make adapted cleanup propagate Compose failures and assert containers/volumes/networks/processes are absent; regression-test injected cleanup failure as nonzero even after successful assertions and document recovery diagnostics.
- [x] 2.3 Add optional isolated evidence/output parameters to reused runners, portable Node resolution and explicit current-source frontend build identity; verify standalone defaults remain valid, outputs do not overwrite earlier story evidence and a stale build is rejected.
- [x] 2.4 Enforce offline default profiles, scrub provider/config overrides and restrict provider transports to owned synthetic endpoints; test inherited-key canaries and attempted external provider connections, with no production fixture/barrier route exposure.

## 3. Foundation, fixtures and evidence stages

- [x] 3.1 Adapt A01 quick smoke/contracts/migration/runtime-role checks without extending the existing quick command; run both commands' focused lifecycle regressions and confirm the aggregate report records actual schema heads.
- [x] 3.2 Integrate A02 actual owner lifecycle/Mailpit acceptance; verify registration, verification, recovery, revoked/expired sessions, CSRF and two-organization denial on owned targets with desktop/narrow evidence.
- [x] 3.3 Integrate A03 development fixture determinism, PDF/EML rendering, adversarial/source lineage and runtime-label isolation plus demo setup/reset; test no genuine sealed-root or 064-module access and map each 016–021 assertion explicitly.
- [x] 3.4 Integrate A04 intake/file safety/normalization/content/provenance/finalization checks and 028 upload-request API verifier; verify scan failure, unsafe/partial inputs, exclusion, scoped originals, digest/expiry and rollback with per-story results.
- [x] 3.5 Document stage isolation, fixture provenance and evidence classes in the acceptance guide; verify every A01–A04 manifest entry resolves to an executed assertion and valid output artifact.

## 4. Connected browser journey and progress

- [x] 4.1 Add A05 browser CSV/EML/text-PDF upload, finalization and Start analysis on real services using offline provider workers; verify produced case/submission/document identity and both auto-clear/review outcomes without case/result seeding.
- [x] 4.2 Assert real-worker progress, dismissal/reopening across navigation, reload and reconnect with harness-only bounded barriers; verify accepted counts against database/API state and ensure no mocked business/progress responses in this journey.
- [x] 4.3 Continue through overview filter/count links, queue paging/return context and cited original evidence; verify exact values, unknown distinctions and foreign/read-only denial against persisted results.
- [x] 4.4 Correct fields and eligible links on produced cases, assert immutable provenance/stale peers and explicit rerun; verify input/run counters, unchanged retry/no-op behavior and pinned prior runs without automatic processing.
- [x] 4.5 Exercise resolve/reject/request-information on separate eligible produced cases, immutable receipts/history and filtered Save & next; verify rationale/scope/role fences and persistence after reload/API restart.
- [x] 4.6 Integrate existing complete-review scenarios for broader shared/duplicate/line-discovery and uncertain-response states; verify their evidence is labeled by setup provenance and document connected journey assertions and diagnostic stage usage.

## 5. Providers, experience, Evaluation and recovery

- [x] 5.1 Integrate A06 offline matching/PDF SDK runners, recorded replay, Linux extraction/matching/rules/explanation checks and 070 adapter boundary tests; verify ambiguity/abstention, exact controls, disabled/failure/fallback and zero external provider calls with historical live links preserved.
- [x] 5.2 Adapt A07 queue/case/check-card/carousel presentation regressions to dynamic owned origins/output paths; verify desktop/390px and applicable 1000px, keyboard/focus/reduced motion and empty/error/stale/duplicate/waiting/rejected states, with mock hash and evidence-class labels documented.
- [x] 5.3 Integrate A08 Evaluation capability using labeled development publication; verify unavailable/unmeasured/undefined/zero/error, run selection, roles/revocation, immutable retries/conflicts and API restart persistence without 064 execution or held-out claims.
- [x] 5.4 Integrate A09 R01–R12 recovery and current-head matching/PDF/progress boundaries; verify stale/superseded results, lease fencing, atomic import, failed rerun retention and no provider redispatch, recording any actual current baseline failures without waivers.
- [x] 5.5 Document A06–A09 limitations, standalone-versus-connected evidence and paid/live boundaries; validate every stage's required assertion list and ensure unexpected skips prevent success.

## 6. Complete gate and review handoff

- [x] 6.1 Run focused harness lifecycle/report/security tests, touched-code lint/format and relevant browser/contracts/service checks; record exact commands/results and resolve regressions without modifying unrelated 064 work.
- [x] 6.2 Execute the documented full command on a fresh owned target, fix observed failures and rerun affected checks plus a complete final gate; verify all dependency mappings, stable source/build identity, A01–A10 results, zero paid calls and successful cleanup in one report.
- [x] 6.3 Verify a second invocation uses fresh resources/evidence, and complete real startup-failure/interruption/cleanup-failure controls; confirm nonzero failures and preserved neighboring resources with retained sanitized reports.
- [x] 6.4 Review report/capture completeness and sampled mock comparisons against the pinned build; record observed runtime/platform/accessibility limits and update 069 task/backlog/index consistently for review, with final pass/demo rehearsal separate and 064 independent.

## Workflow follow-up

- Review the completed implementation and evidence before separately requested sync/archive.
- After E2E failures are resolved, perform the final visual/documentation pass and rehearse the demo against the identified build.
