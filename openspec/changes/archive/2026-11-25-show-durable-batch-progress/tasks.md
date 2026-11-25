# Tasks

## 1. Progress contracts and persistence

- [x] 1.1 Define closed versioned internal observations and batch-progress-v1 read models with identities, generations, sequences, cohorts, nullable totals, dispositions and separate observation/progress timestamps; verify both service contract copies accept valid fixtures and reject mismatches, malformed counts and unsupported versions while legacy contracts remain readable.
- [x] 1.2 Add explicit workflow snapshot/application projection migrations, indexes and narrow grants with lease/generation/sequence fences and bounded attempt history; verify disposable PostgreSQL migration/role checks, duplicate updates, expired-lease writes including lock waits and restart recovery.
- [x] 1.3 Document progress capability negotiation, schema deployment/rollback and count meanings in database/README.md, backend/ANALYSIS.md and agentic-workflow/PIPELINE.md; verify documentation matches contract fixtures and migrations without startup migration or frozen-envelope rewrites.

## 2. Real workflow observations

- [x] 2.1 Add bounded progress-frame streaming to deterministic business child execution and multiplexed assisted/PDF broker paths, preserving one-shot skeleton behavior; verify tests in the durable worker suite cover malformed/oversized frames, unknown members, ordering, renewal, deadlines and child cleanup.
- [x] 2.2 Instrument business registry extraction/matching and reconciliation/explanation/validation boundaries with per-stage request and member-work counters; verify controlled intermediate-event tests demonstrate interleaving, completed-stage semantics and no manufactured file counts.
- [x] 2.3 Project supervisor-owned PDF extraction/replay activity and terminal failures with bounded flush frequency; verify extraction broker tests distinguish recorded replay from new dispatch, reject lost-lease writes and preserve paid-call accounting using zero real provider calls.
- [x] 2.4 Expose versioned durable stage status under negotiated capability and preserve snapshots during heartbeat renewal; verify repeated status reads, bounded retry replacement and older-job unavailable detail, and update workflow status documentation/examples.

## 3. Application projection and authorized APIs

- [x] 3.1 Integrate ordered progress projection into existing sync polling and terminal import/disposition handling; verify backend/tests/test_sync.py coverage for stale responses, identity mismatch, restart, accepted/historical/invalid/superseded dispositions and idempotent promotion without business outcome changes.
- [x] 3.2 Implement authorized submission progress and paginated request detail reads, deriving prior readiness and honest occurrence counts from persisted intake membership; verify backend/tests/test_analysis_requests.py coverage for multi-invoice CSVs, repeated full-registry work, excluded files, missing denominators and foreign/revoked readers.
- [x] 3.3 Add bounded organization discovery for unfinished initial submissions with safe summaries and current authorization; verify multiple batches, pagination, no-write inspection and reload discovery without local operation history.
- [x] 3.4 Implement deterministic active-stage selection, freshness and terminal summary rules; verify fake-clock tests distinguish queued, no recent advancement, unavailable observation, partial failure and completed dispositions, with heartbeat separate from progress.
- [x] 3.5 Update application/workflow HTTP contract snapshots and owning docs with endpoints, limits, defaults and compatibility behavior; verify backend/.venv/bin/python scripts/contracts.py check and relevant API contract tests.

## 4. Workspace progress experience

- [x] 4.1 Add one authorized workspace progress controller above routed content, scoped cache/revision guards, paginated discovery and bounded non-overlapping polling with visibility pause/reconnect; verify component tests for route navigation, multiple submissions, late replies, timeout recovery, session end and organization switches.
- [x] 4.2 Connect AnalysisStart accepted receipts and recovered submissions to the controller, replacing duplicate execution polling without changing uncertain-command retry identity; verify frontend/src/intake/AnalysisStart.test.tsx regressions and exact retry recovery after reload.
- [x] 4.3 Build the five-icon tinted carousel and concise current/concurrent-stage explanation with 1.4-second transforms/fades, reduced motion and actual queued/failure/unavailable/final summaries; verify component tests for every stage, fast skipped observations, interruption mid-transition, null denominators and terminal states without simulated timers.
- [x] 4.4 Add dismissible dialog, workspace View progress banner and bounded submission selector, with final-summary retention and batch-detail reopening; verify background browsing continues processing, reload restores active work on another route and keyboard focus returns correctly.
- [x] 4.5 Verify keyboard/screen-reader semantics, change-only polite announcements, contrast and desktop/390-pixel layouts with long synthetic names; capture visual evidence against mocks/index.html and mocks/README.md and document the actual production flow in frontend/README.md.

## 5. Integrated acceptance

- [x] 5.1 Exercise real durable worker-to-sync-to-application progress on synthetic CSV/EML/PDF with controlled providers: intermediate observations, mixed failures, restart/lease replacement, disconnect/reconnect, stale responses, repeated registry work and final totals; record zero paid calls and unchanged idempotent business acceptance.
- [x] 5.2 Exercise large synthetic submission inspection up to supported bounds, including 1,000-request metadata pagination fixtures and explicit over-capacity behavior; verify bounded response sizes, correct cohorts and no truncation or unbounded per-submission browser polling.
- [x] 5.3 Run relevant backend/workflow suites and frontend lint/test/build plus contract, migration and OpenSpec validation; record browser background-navigation/reload evidence and remaining limitations in tasks/xSyncrAI-074.md, keeping backlog/index status consistent with actual acceptance and review.

## 6. Review timing follow-up

- [x] 6.1 Poll the visible workspace every 2.5 seconds and schedule successful workflow observations two seconds apart; verify fake-clock frontend polling and backend sync-delay regression tests without changing failure backoff.
- [x] 6.2 Keep observed dialog stages visible for at least one second, coalesce rapid updates and cancel waits on close/scope/unavailability; verify dwell/reopen/cancellation tests, analysis-start regressions, typecheck, lint and production build, and update the design/spec and owning docs.

## 7. Review regression and mock alignment

- [x] 7.1 Select the earliest unfinished batch cohort, including queued peers before later running work; verify the three-phase regression that previously selected outcomes before another request started extraction.
- [x] 7.2 Move detailed telemetry to collapsed Processing details, retain visible exceptional-state feedback and allow 1.4 seconds of transition plus one settled second; verify progress/analysis-start, disclosure and timing tests plus production build and owning documentation.

## 8. Confirmed completion recap

- [x] 8.1 Preserve every confirmed completed intermediate stage, including readiness, and visit them in order even when a poll or initial opening sees the whole batch complete; verify all-five initial completion, extraction-to-completion jump, timing, cancellation and unavailable-stage tests.
- [x] 8.2 Label recapped work completed, keep actual results available, retain the concise dialog and update the design/spec/docs; verify progress/analysis-start regressions, typecheck, lint and production build.

## Workflow follow-up

- Begin implementation only after a separate apply request for xSyncrAI-074.
- Archive and sync eligible specs only through the requested review/archive workflow after acceptance evidence is available.

## 9. Recording regression

- [x] 9.1 Start the presentation at readiness, visit intermediate cards with missing detail explicit, and freeze the cursor through observation outages; test the recorded extraction-to-outcomes gap and verify the production build.
