# Tasks

## 1. Durable work and authority

- [x] 1.1 Add the explicit post-app_0008 application migration for validation metadata, constraints and discovery indexes; verify fresh/populated upgrade and disposable downgrade/upgrade, and document explicit deployment/rollback in database guidance.
- [x] 1.2 Add narrow audited service claim/renew/finish capabilities with reset/organization fencing; verify non-admin runtime grants, cross-tenant denial, invalid transitions and stale/expired token rejection in the database harness.
- [x] 1.3 Implement discovery of admitted pending documents including pre-migration staged rows, persisted retries and lease recovery; verify no work for unadmitted attempts, concurrent claims, restart after claim and no mutation of historical validated/finalized rows without provenance.

## 2. Private bytes and validation engines

- [x] 2.1 Extend private storage with locked no-follow read and validated-access helpers; test missing/changed files, symlinks, hash/length mismatch, mutation before use and no deletion of admitted evidence; document the 024 accessor handoff in backend/INTAKE.md.
- [x] 2.2 Implement bounded streaming scanner adapter with strict clean/FOUND/error interpretation and sanitized metadata; test timeout, malformed/truncated response, scan limits and unavailable signatures; verify isolated real ClamAV clean/EICAR behavior and document settings.
- [x] 2.3 Select and lock parser dependencies and implement credential-free/network-disabled resource-bounded subprocess execution; verify memory/time/output limits, child termination/reaping, denied network access and no secret inheritance; document Linux/Compose prerequisites and native-host fail-closed behavior.
- [x] 2.4 Implement versioned PDF, CSV, TXT and EML profiles from design.md; verify scan precedes every parser call, valid generated fixtures pass, spoofed/binary/malformed/encrypted/active/attachment/HTML inputs fail, and format/resource boundaries behave as documented.

## 3. Automatic processing and inspection

- [x] 3.1 Integrate supervised API-lifespan polling with bounded concurrency, conditional completion, backoff and graceful shutdown; verify database-free startup, dependency recovery, claim loss during external work and restart with pending documents without blocking API liveness.
- [x] 3.2 Persist mixed per-file outcomes and extend authorized batch inspection with safe validation metadata; verify cross-org denial, no private path/content leakage, exact original occurrence mapping and equal-payload replay after success/failure/restart.
- [x] 3.3 Publish a new immutable additive contract candidate and refresh consumer snapshots through existing tooling; verify exporter/compatibility/provenance checks and old-response compatibility, and document the new inspection semantics without editing earlier releases.

## 4. Local lifecycle and safety

- [x] 4.1 Enable automatic validation/scanner startup in configured Compose and demo intake environments, with truthful readiness and shutdown; verify automatic progress, scanner outage/recovery and database-free host diagnostics; update backend/localdev guides and relevant architecture ownership notes.
- [x] 4.2 Extend demo fencing/reset ownership to validator readers and child processes; verify stop-before-removal, interrupted reset recovery, stale-completion rejection and neighbor/unrelated resource preservation in disposable projects; update reset guidance.
- [x] 4.3 Preserve existing admission byte/count/wire/deadline limits and cleanup rules; verify boundary/chunked rejection, no validation work on admission failure and retained failed/admitted evidence excluded from transfer cleanup.

## 5. Integrated acceptance

- [x] 5.1 Run backend make check, aggregate scripts/contracts.py check, database.verify and the focused intake/validation harnesses; record actual commands/results and unresolved limitations in tasks/xSyncrAI-023.md.
- [x] 5.2 Run isolated real upload-to-validation acceptance for all four profiles, mixed safe/EICAR files, spoofed content, scanner failure/recovery, concurrent consumers, process restart and demo reset; verify stable mapping and no analysis/finalization side effects using synthetic inputs only.
- [x] 5.3 Run relevant frontend/workflow consumer checks, strict OpenSpec validation, backlog consistency, scoped links and diff checks; synchronize story/task/index status based on evidence without declaring downstream stories complete.

## Workflow follow-up

- Review delivered acceptance and proposed restricted format policy before separately requesting sync/archive; do not commit, push or archive automatically.
