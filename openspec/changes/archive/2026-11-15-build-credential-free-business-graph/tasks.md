# Tasks

## 1. Executable boundaries and sample evidence

- [x] 1.1 Add closed local request/result/stage models with immutable nested input and explicit supported limits; verify unknown fields, evaluation metadata, oversized collections, unsupported versions/shapes and identity/revision separation with contract tests.
- [x] 1.2 Add metadata/reference/observation projection checks against pinned 7.2.0 schemas and semantic validators; verify no backend Python imports or released artifact changes and negative correlation/check-state cases fail.
- [x] 1.3 Add canonical CSV sample content/manifest and resolver; test hash/profile/identity, exact record-2 citations and out-of-manifest rejection; document supported input bounds and unsupported corrections/formats in workflow README.

## 2. Bounded adapters and execution control

- [x] 2.1 Add stage-specific extract/suggest/explain contracts and credential-free default/scripted adapters; test malformed responses, unconfirmed AI suggestions, null model metadata and absence of authority/tool access; document stub semantics alongside interfaces.
- [x] 2.2 Add single-owner attempt/deadline control with injectable clock/sleep/jitter and cancellable calls; test transient-only retry, malformed extraction without repair, two-attempt operation cap, six-call ceiling, timeout cancellation, Retry-After fitting and deadline exhaustion including final validation.

## 3. Business graph and advisory result

- [x] 3.1 Compile the sequential graph with isolated state and stage-owned outputs; verify actual stage order, immutable request preservation, repeated invocations and no diagnostic behavior changes with graph tests.
- [x] 3.2 Implement sample field validation, Decimal line arithmetic and declared matching/check stubs; test changed values alter arithmetic, invalid scale is retained as an input finding, and missing date/PO retains arithmetic with dependent unable_to_evaluate checks.
- [x] 3.3 Implement review analysis, explicit stub limitations and false production eligibility; validate derived lineage and grounded explanation/fallback, testing invented citations, cycles, correlation tampering and no completed output on final validation failure.
- [x] 3.4 Document graph stage/adapter replacement points and 045–050 ownership in workflow README; verify documentation matches executable sample and does not claim production reconciliation or application import.

## 4. One-shot walkthrough and integration

- [x] 4.1 Add separate bounded-stdin business command and sample JSON; subprocess tests verify success JSON, exits 0/2/1, sanitized failures with empty stdout, and execution without credentials/services. Document the exact runnable command in workflow README.
- [x] 4.2 Run workflow `make check`, root `backend/.venv/bin/python scripts/contracts.py check`, strict OpenSpec validation, backlog consistency and diff checks; verify existing HTTP/CLI diagnostics remain compatible and released contract files have no diff.
- [x] 4.3 Record commands, sample evidence and limitations in tasks/xSyncrAI-044.md; synchronize only 044's backlog/task/index status according to acceptance and pending review, regenerate backlog if status changes, and verify render consistency.

## Workflow follow-up

- User reviews implementation evidence before archive; archive/sync/commit/push require their corresponding authorization.
