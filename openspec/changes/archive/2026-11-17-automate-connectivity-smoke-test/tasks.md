# Tasks

## 1. Isolated orchestration and lifecycle

- [x] 1.1 Add the shell entry and Python orchestrator with prerequisite checks, sanitized environment, unique Compose ownership, dynamic loopback ports and harness-only disabled evidence consumers; verify missing-tool/browser refusal and effective Compose configuration, and document prerequisites and scope in the local development guide.
- [x] 1.2 Implement bounded subprocess/readiness handling, signal cleanup and private stage summaries; add focused lifecycle tests for partial startup, timeout, interruption, cleanup failure and refusing external targets, and verify unrelated sentinel resources remain intact in disposable fault runs.

## 2. Database and migration acceptance

- [x] 2.1 Add admin-context revision-set assertions derived from checkout Alembic heads for all three histories; verify a deliberately incomplete empty target is classified as migration mismatch, explicit upgrade repairs it, and repeated initialization passes without editing migration sources. Document the distinction from printing current revisions.
- [x] 2.2 Integrate restricted runtime access checks with bounded database outage classification; verify PostgreSQL stop fails readiness, restoration passes readiness/heads, and no runtime credential receives migration authority. Add focused checks that unrelated errors cannot satisfy expected-failure gates.

## 3. Real browser and outage acceptance

- [x] 3.1 Add the dedicated pinned-Playwright browser entry and bounded parent/browser protocol; verify actual `/diagnostics` UI submission, fresh UUID correlation, response contract and visible result fields through Compose services without mocked responses. Document the browser command as launcher-owned.
- [x] 3.2 Implement same-page success → workflow outage → accessible failure/cleared success → recovery; verify correlated 503 and independent API liveness using real stopped/restored workflow service.
- [x] 3.3 Implement same-page application outage/retry and database-independent diagnostic phases; verify actual API stop/restoration and successful React round trip with PostgreSQL stopped while the separate database gate reports failure.

## 4. Integrated verification and review evidence

- [x] 4.1 Run the documented one-command smoke twice, plus startup-failure and interruption fault runs; record platform, stage outcomes, correlation evidence and owned-resource cleanup, with zero exit only for complete successful acceptance. Verify private summaries/logs contain no credentials.
- [x] 4.2 Run affected Python lint/tests and frontend checks/build, root HTTP contract check, strict OpenSpec validation, backlog consistency and local-link/diff checks; record results and limitations in the story task and align its status with delivered evidence without altering 044.
